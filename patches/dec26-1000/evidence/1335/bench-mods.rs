mod old {
use std::{
    borrow::Cow,
    collections::{BTreeMap, btree_map::Entry},
    env, fs,
    io::{self, BufRead, BufReader, Read},
    path::{Path, PathBuf},
};

use super::SkillRuntimeSettings;
use serde_derive::Deserialize;

const MAX_SKILL_FILE_BYTES: u64 = 256 * 1024;
const REUSE_BODY_BYTES: usize = 8 * 1024;
const MAX_SKILLS: usize = 128;
const MAX_DESCRIPTION_CHARACTERS: usize = 1024;

#[derive(Clone, Copy)]
pub(crate) enum BodyMode<'a> {
    Omit,
    Selected(&'a str),
    #[cfg(test)]
    Include,
}

impl BodyMode<'_> {
    fn for_package(self, package_id: &str) -> Self {
        match self {
            Self::Selected(id) => id
                .strip_prefix(package_id)
                .and_then(|suffix| suffix.strip_prefix(':'))
                .map_or(Self::Omit, Self::Selected),
            mode => mode,
        }
    }

    fn includes(self, name: &str) -> bool {
        match self {
            Self::Omit => false,
            Self::Selected(selected) => selected == name,
            #[cfg(test)]
            Self::Include => true,
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum SkillSource {
    User,
    Project,
    Plugin,
}

impl SkillSource {
    pub(crate) fn as_str(self) -> &'static str {
        match self {
            Self::User => "user",
            Self::Project => "project",
            Self::Plugin => "plugin",
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct SkillDocument {
    pub(crate) id: String,
    pub(crate) enabled: bool,
    pub(crate) name: String,
    pub(crate) description: String,
    pub(crate) body: String,
    pub(crate) path: PathBuf,
    pub(crate) source: SkillSource,
}

#[derive(Debug, Deserialize)]
struct SkillFrontmatter {
    name: String,
    description: String,
    #[serde(rename = "license")]
    _license: Option<String>,
    compatibility: Option<String>,
    #[serde(rename = "metadata")]
    _metadata: Option<BTreeMap<String, String>>,
    #[serde(rename = "allowed-tools")]
    _allowed_tools: Option<String>,
}

pub(crate) fn discover_skills(
    cwd: &Path,
    settings: &SkillRuntimeSettings,
    body_mode: BodyMode<'_>,
) -> Result<(Vec<SkillDocument>, Vec<String>), String> {
    let project_root = workspace_root(cwd).join(".proteus/skills");
    let user_root = user_skills_root();
    let mut skills = discover_from_roots(user_root.as_deref(), &project_root, body_mode)?;
    let mut warnings = Vec::new();
    let mut bytes = Vec::new();
    for package in &settings.packages {
        let body_mode = body_mode.for_package(&package.id);
        let root = package.root.join("skills");
        let entries = match fs::read_dir(&root) {
            Ok(entries) => entries,
            Err(error) if error.kind() == io::ErrorKind::NotFound => continue,
            Err(error) => {
                warnings.push(plugin_warning(
                    &package.id,
                    format_args!("{}: {error}", root.display()),
                ));
                continue;
            }
        };
        for entry in entries {
            let result = (|| {
                let entry = entry.map_err(|error| error.to_string())?;
                if !could_be_skill_directory(&entry) {
                    return Ok(None);
                }
                let directory = entry.path();
                let path = directory.join("SKILL.md");
                if !directory.is_dir() {
                    return Ok(None);
                }
                let Some(size_hint) = skill_file_size(&path) else {
                    return Ok(None);
                };
                let path = path.canonicalize().map_err(|error| error.to_string())?;
                if !path.starts_with(&package.root) {
                    return Err(format!(
                        "plugin skill escapes package root: {}",
                        path.display()
                    ));
                }
                let name = directory
                    .file_name()
                    .and_then(|name| name.to_str())
                    .ok_or_else(|| "skill directory name is not UTF-8".to_string())?;
                let mut skill = parse_skill_file(
                    path,
                    name,
                    SkillSource::Plugin,
                    body_mode,
                    size_hint,
                    &mut bytes,
                )?;
                skill.id = format!("{}:{}", package.id, skill.name);
                skill.enabled = package.enabled;
                Ok(Some(skill))
            })();
            match result {
                Ok(Some(skill)) => {
                    // Plugin skills only append to this catalog. Once a valid
                    // entry would exceed the cap, later files cannot change
                    // the error or make the accumulated warnings observable.
                    if skills.len() == MAX_SKILLS {
                        return Err(format!("skill discovery exceeds {MAX_SKILLS} skills"));
                    }
                    skills.push(skill);
                }
                Ok(None) => {}
                Err(error) => warnings.push(plugin_warning(&package.id, format_args!("{error}"))),
            }
        }
    }
    for skill in &mut skills {
        skill.enabled &= !settings.disabled.contains(&skill.id);
    }
    skills.sort_by(|a, b| a.id.cmp(&b.id));
    Ok((skills, warnings))
}

fn plugin_warning(package_id: &str, detail: std::fmt::Arguments<'_>) -> String {
    format!("plugin {package_id:?}: {detail}")
}

fn user_skills_root() -> Option<PathBuf> {
    env::var_os("PROTEUS_HOME")
        .map(PathBuf::from)
        .or_else(|| env::var_os("HOME").map(|home| PathBuf::from(home).join(".proteus")))
        .map(|root| root.join("skills"))
}

fn workspace_root(cwd: &Path) -> PathBuf {
    cwd.ancestors()
        .find(|ancestor| ancestor.join(".git").exists())
        .unwrap_or(cwd)
        .to_path_buf()
}

pub(crate) fn discover_from_roots(
    user_root: Option<&Path>,
    project_root: &Path,
    body_mode: BodyMode<'_>,
) -> Result<Vec<SkillDocument>, String> {
    let mut skills = BTreeMap::new();
    let mut bytes = Vec::new();
    if let Some(root) = user_root {
        insert_root(&mut skills, root, SkillSource::User, body_mode, &mut bytes)?;
    }
    insert_root(
        &mut skills,
        project_root,
        SkillSource::Project,
        body_mode,
        &mut bytes,
    )?;
    if skills.len() > MAX_SKILLS {
        return Err(format!(
            "skill discovery found {} skills; maximum is {MAX_SKILLS}",
            skills.len()
        ));
    }
    Ok(skills.into_values().collect())
}

fn could_be_skill_directory(entry: &fs::DirEntry) -> bool {
    // A known non-directory cannot contain SKILL.md. Preserve links and
    // unknown types for the existing is_dir and canonical-path checks.
    !entry
        .file_type()
        .is_ok_and(|kind| !kind.is_dir() && !kind.is_symlink())
}

fn ordered_candidate_names(entries: fs::ReadDir) -> io::Result<Vec<PathBuf>> {
    let mut candidates = Vec::new();
    for entry in entries {
        let entry = entry?;
        if could_be_skill_directory(&entry) {
            candidates.push(PathBuf::from(entry.file_name()));
        }
    }
    candidates.sort();
    Ok(candidates)
}

fn insert_root(
    skills: &mut BTreeMap<String, SkillDocument>,
    root: &Path,
    source: SkillSource,
    body_mode: BodyMode<'_>,
    bytes: &mut Vec<u8>,
) -> Result<(), String> {
    let entries = match fs::read_dir(root) {
        Ok(entries) => entries,
        Err(error) if error.kind() == io::ErrorKind::NotFound => return Ok(()),
        Err(error) => {
            return Err(format!(
                "failed to read {} skills root {}: {error}",
                source.as_str(),
                root.display()
            ));
        }
    };
    let canonical_root = root
        .canonicalize()
        .map_err(|error| format!("failed to resolve skills root {}: {error}", root.display()))?;
    let candidates = ordered_candidate_names(entries).map_err(|error| {
        format!(
            "failed to enumerate skills root {}: {error}",
            root.display()
        )
    })?;

    let mut directory = PathBuf::new();
    for name in candidates {
        directory.clear();
        directory.push(root);
        directory.push(name);
        if !directory.is_dir() {
            continue;
        }
        let path = directory.join("SKILL.md");
        let Some(size_hint) = skill_file_size(&path) else {
            continue;
        };
        let canonical_path = path
            .canonicalize()
            .map_err(|error| format!("failed to resolve {}: {error}", path.display()))?;
        if !canonical_path.starts_with(&canonical_root) {
            return Err(format!(
                "skill file escapes its {} root: {}",
                source.as_str(),
                path.display()
            ));
        }
        let directory_name = directory
            .file_name()
            .and_then(|name| name.to_str())
            .ok_or_else(|| format!("skill directory name is not UTF-8: {}", directory.display()))?;
        let document = parse_skill_file(
            canonical_path,
            directory_name,
            source,
            body_mode,
            size_hint,
            bytes,
        )?;
        // Each source is scanned once, user before project. The selected
        // document already records both the root identity and duplicate path.
        match skills.entry(document.name.clone()) {
            Entry::Occupied(entry) if entry.get().source == source => {
                return Err(format!(
                    "duplicate skill name '{}' in {} and {}",
                    document.name,
                    entry.get().path.display(),
                    document.path.display()
                ));
            }
            Entry::Occupied(mut entry) => {
                entry.insert(document);
            }
            Entry::Vacant(entry) => {
                entry.insert(document);
            }
        }
    }
    Ok(())
}

fn skill_file_size(path: &Path) -> Option<u64> {
    // This replaces the same metadata lookup as Path::is_file(); a stale
    // size only affects the reservation, never the read or its validation.
    let metadata = path.metadata().ok()?;
    metadata.is_file().then_some(metadata.len())
}

fn parse_skill_file(
    path: PathBuf,
    directory_name: &str,
    source: SkillSource,
    body_mode: BodyMode<'_>,
    size_hint: u64,
    bytes: &mut Vec<u8>,
) -> Result<SkillDocument, String> {
    let mut file = fs::File::open(&path)
        .map_err(|error| format!("failed to open {}: {error}", path.display()))?;
    if bytes.capacity() > MAX_SKILL_FILE_BYTES as usize {
        *bytes = Vec::new();
    }
    bytes.clear();
    let mut limited = file.by_ref().take(MAX_SKILL_FILE_BYTES + 1);
    // A successful document's name must equal its directory name. Only
    // that selected document needs to retain the instruction body.
    let keep_body = body_mode.includes(directory_name);
    let (bytes_read, tail_utf8) = if keep_body {
        if size_hint >= REUSE_BODY_BYTES as u64 {
            // Include the overflow probe; an exact-cap file doesn't need
            // a geometric allocation just to detect EOF.
            bytes.reserve_exact(size_hint.min(MAX_SKILL_FILE_BYTES) as usize + 1);
        }
        limited.read_to_end(bytes).map(|count| (count, true))
    } else {
        read_skill_metadata(BufReader::new(limited), bytes)
    }
    .map_err(|error| format!("failed to read {}: {error}", path.display()))?;
    if bytes_read as u64 > MAX_SKILL_FILE_BYTES {
        return Err(format!(
            "skill file exceeds {MAX_SKILL_FILE_BYTES} bytes: {}",
            path.display()
        ));
    }
    let invalid_utf8 = || format!("skill file is not UTF-8: {}", path.display());
    if !tail_utf8 {
        return Err(invalid_utf8());
    }
    // A large selected skill can keep the bytes already read. Catalog and
    // small selections continue to reuse their caller's compact scratch buffer.
    let content = if keep_body && bytes.len() >= REUSE_BODY_BYTES {
        Cow::Owned(String::from_utf8(std::mem::take(bytes)).map_err(|error| {
            *bytes = error.into_bytes();
            invalid_utf8()
        })?)
    } else {
        Cow::Borrowed(std::str::from_utf8(bytes).map_err(|_| invalid_utf8())?)
    };
    let (yaml, body) = split_frontmatter(&content)
        .map_err(|error| format!("invalid {}: {error}", path.display()))?;
    let frontmatter: SkillFrontmatter = serde_yaml::from_str(yaml)
        .map_err(|error| format!("invalid YAML frontmatter in {}: {error}", path.display()))?;
    validate_name(&frontmatter.name)?;
    if frontmatter
        .compatibility
        .as_ref()
        .is_some_and(|value| value.is_empty() || value.chars().nth(500).is_some())
    {
        return Err("invalid skill compatibility field".into());
    }
    if frontmatter.name != directory_name {
        return Err(format!(
            "skill name '{}' must match directory '{}': {}",
            frontmatter.name,
            directory_name,
            path.display()
        ));
    }
    let description = frontmatter.description.trim();
    if description.is_empty() {
        return Err(format!(
            "skill description must not be empty: {}",
            path.display()
        ));
    }
    if description
        .chars()
        .nth(MAX_DESCRIPTION_CHARACTERS)
        .is_some()
    {
        return Err(format!(
            "skill description exceeds {MAX_DESCRIPTION_CHARACTERS} characters: {}",
            path.display()
        ));
    }
    let body = if keep_body {
        let left = body.trim_start();
        let start = content.len() - left.len();
        let end = start + left.trim_end().len();
        match content {
            Cow::Owned(mut text) if end - start >= text.len() / 2 => {
                text.truncate(end);
                text.drain(..start);
                text.shrink_to_fit();
                text
            }
            // A large header or padding must not pin a mostly empty buffer.
            content => content[start..end].to_owned(),
        }
    } else {
        String::new()
    };
    Ok(SkillDocument {
        id: frontmatter.name.clone(),
        enabled: true,
        name: frontmatter.name,
        description: if description.len() == frontmatter.description.len() {
            frontmatter.description
        } else {
            description.to_owned()
        },
        body,
        path,
        source,
    })
}

/// Keep the header but validate the whole file, including an omitted body.
fn read_skill_metadata(
    mut reader: impl BufRead,
    header: &mut Vec<u8>,
) -> io::Result<(usize, bool)> {
    reader.read_until(b'\n', header)?;
    if header.as_slice() != b"---\n" && header.as_slice() != b"---\r\n" {
        // Let the shared parser diagnose malformed frontmatter after the
        // original whole-file size and UTF-8 checks.
        reader.read_to_end(header)?;
        return Ok((header.len(), true));
    }
    loop {
        let start = header.len();
        if reader.read_until(b'\n', header)? == 0 {
            // Preserve the legacy closing-marker-at-EOF fallback.
            return Ok((header.len(), true));
        }
        if closes_frontmatter(&header[start..]) {
            let (tail_len, tail_utf8) = read_utf8_tail(reader)?;
            return Ok((header.len() + tail_len, tail_utf8));
        }
    }
}

fn closes_frontmatter(line: &[u8]) -> bool {
    let end = line
        .iter()
        .rposition(|byte| !matches!(byte, b'\r' | b'\n'))
        .map_or(0, |index| index + 1);
    &line[..end] == b"---"
}

fn read_utf8_tail(mut reader: impl Read) -> io::Result<(usize, bool)> {
    let mut buffer = [0; 8192 + 3];
    let mut carry = 0;
    let mut count = 0;
    let mut valid = true;
    loop {
        let read = match reader.read(&mut buffer[carry..]) {
            Ok(0) => return Ok((count, valid && carry == 0)),
            Ok(read) => read,
            Err(error) if error.kind() == io::ErrorKind::Interrupted => continue,
            Err(error) => return Err(error),
        };
        count += read;
        // Keep reading even past invalid UTF-8, so overflow/I/O errors
        // still take precedence over the UTF-8 diagnostic.
        if !valid {
            continue;
        }
        let end = carry + read;
        carry = 0;
        if let Err(error) = std::str::from_utf8(&buffer[..end]) {
            if error.error_len().is_some() {
                valid = false;
            } else {
                let start = error.valid_up_to();
                buffer.copy_within(start..end, 0);
                carry = end - start;
            }
        }
    }
}

fn split_frontmatter(content: &str) -> Result<(&str, &str), &'static str> {
    let opening_len = if content.starts_with("---\n") {
        4
    } else if content.starts_with("---\r\n") {
        5
    } else {
        return Err("missing opening YAML frontmatter marker");
    };
    let remainder = &content[opening_len..];
    let mut offset = opening_len;
    for line in remainder.split_inclusive('\n') {
        if closes_frontmatter(line.as_bytes()) {
            let yaml = &content[opening_len..offset];
            let body = &content[offset + line.len()..];
            return Ok((yaml, body));
        }
        offset += line.len();
    }
    if remainder.ends_with("---") {
        return Ok((&content[opening_len..content.len() - 3], ""));
    }
    Err("missing closing YAML frontmatter marker")
}

fn validate_name(name: &str) -> Result<(), String> {
    if name.is_empty() || name.len() > 64 || name.contains("--") {
        return Err("skill name must contain 1..=64 ASCII characters".to_owned());
    }
    let bytes = name.as_bytes();
    if !bytes[0].is_ascii_alphanumeric() || !bytes[bytes.len() - 1].is_ascii_alphanumeric() {
        return Err(format!(
            "invalid skill name '{name}': first and last characters must be alphanumeric"
        ));
    }
    if !bytes
        .iter()
        .all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit() || *byte == b'-')
    {
        return Err(format!(
            "invalid skill name '{name}': use lowercase ASCII letters, digits, and hyphens"
        ));
    }
    Ok(())
}


}
mod new {
use std::{
    borrow::Cow,
    collections::{BTreeMap, btree_map::Entry},
    env, fs,
    io::{self, BufRead, BufReader, Read},
    path::{Path, PathBuf},
};

use super::SkillRuntimeSettings;
use serde_derive::Deserialize;

const MAX_SKILL_FILE_BYTES: u64 = 256 * 1024;
const REUSE_BODY_BYTES: usize = 8 * 1024;
const MAX_SKILLS: usize = 128;
const MAX_DESCRIPTION_CHARACTERS: usize = 1024;

#[derive(Clone, Copy)]
pub(crate) enum BodyMode<'a> {
    Omit,
    Selected(&'a str),
    #[cfg(test)]
    Include,
}

impl BodyMode<'_> {
    fn for_package(self, package_id: &str) -> Self {
        match self {
            Self::Selected(id) => id
                .strip_prefix(package_id)
                .and_then(|suffix| suffix.strip_prefix(':'))
                .map_or(Self::Omit, Self::Selected),
            mode => mode,
        }
    }

    fn includes(self, name: &str) -> bool {
        match self {
            Self::Omit => false,
            Self::Selected(selected) => selected == name,
            #[cfg(test)]
            Self::Include => true,
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum SkillSource {
    User,
    Project,
    Plugin,
}

impl SkillSource {
    pub(crate) fn as_str(self) -> &'static str {
        match self {
            Self::User => "user",
            Self::Project => "project",
            Self::Plugin => "plugin",
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct SkillDocument {
    pub(crate) id: String,
    pub(crate) enabled: bool,
    pub(crate) name: String,
    pub(crate) description: String,
    pub(crate) body: String,
    pub(crate) path: PathBuf,
    pub(crate) source: SkillSource,
}

#[derive(Debug, Deserialize)]
struct SkillFrontmatter {
    name: String,
    description: String,
    #[serde(rename = "license")]
    _license: Option<String>,
    compatibility: Option<String>,
    #[serde(rename = "metadata")]
    _metadata: Option<BTreeMap<String, String>>,
    #[serde(rename = "allowed-tools")]
    _allowed_tools: Option<String>,
}

pub(crate) fn discover_skills(
    cwd: &Path,
    settings: &SkillRuntimeSettings,
    body_mode: BodyMode<'_>,
    mut warnings: Option<&mut Vec<String>>,
) -> Result<Vec<SkillDocument>, String> {
    let project_root = workspace_root(cwd).join(".proteus/skills");
    let user_root = user_skills_root();
    let mut skills = discover_from_roots(user_root.as_deref(), &project_root, body_mode)?;
    let mut bytes = Vec::new();
    for package in &settings.packages {
        let body_mode = body_mode.for_package(&package.id);
        let root = package.root.join("skills");
        let entries = match fs::read_dir(&root) {
            Ok(entries) => entries,
            Err(error) if error.kind() == io::ErrorKind::NotFound => continue,
            Err(error) => {
                if let Some(warnings) = warnings.as_mut() {
                    warnings.push(plugin_warning(
                        &package.id,
                        format_args!("{}: {error}", root.display()),
                    ));
                }
                continue;
            }
        };
        for entry in entries {
            let result = (|| {
                let entry = entry.map_err(|error| error.to_string())?;
                if !could_be_skill_directory(&entry) {
                    return Ok(None);
                }
                let directory = entry.path();
                let path = directory.join("SKILL.md");
                if !directory.is_dir() {
                    return Ok(None);
                }
                let Some(size_hint) = skill_file_size(&path) else {
                    return Ok(None);
                };
                let path = path.canonicalize().map_err(|error| error.to_string())?;
                if !path.starts_with(&package.root) {
                    return Err(format!(
                        "plugin skill escapes package root: {}",
                        path.display()
                    ));
                }
                let name = directory
                    .file_name()
                    .and_then(|name| name.to_str())
                    .ok_or_else(|| "skill directory name is not UTF-8".to_string())?;
                let mut skill = parse_skill_file(
                    path,
                    name,
                    SkillSource::Plugin,
                    body_mode,
                    size_hint,
                    &mut bytes,
                )?;
                skill.id = format!("{}:{}", package.id, skill.name);
                skill.enabled = package.enabled;
                Ok(Some(skill))
            })();
            match result {
                Ok(Some(skill)) => {
                    // Plugin skills only append to this catalog. Once a valid
                    // entry would exceed the cap, later files cannot change
                    // the error or make the accumulated warnings observable.
                    if skills.len() == MAX_SKILLS {
                        return Err(format!("skill discovery exceeds {MAX_SKILLS} skills"));
                    }
                    skills.push(skill);
                }
                Ok(None) => {}
                Err(error) => {
                    if let Some(warnings) = warnings.as_mut() {
                        warnings.push(plugin_warning(&package.id, format_args!("{error}")));
                    }
                }
            }
        }
    }
    for skill in &mut skills {
        skill.enabled &= !settings.disabled.contains(&skill.id);
    }
    skills.sort_by(|a, b| a.id.cmp(&b.id));
    Ok(skills)
}

fn plugin_warning(package_id: &str, detail: std::fmt::Arguments<'_>) -> String {
    format!("plugin {package_id:?}: {detail}")
}

fn user_skills_root() -> Option<PathBuf> {
    env::var_os("PROTEUS_HOME")
        .map(PathBuf::from)
        .or_else(|| env::var_os("HOME").map(|home| PathBuf::from(home).join(".proteus")))
        .map(|root| root.join("skills"))
}

fn workspace_root(cwd: &Path) -> PathBuf {
    cwd.ancestors()
        .find(|ancestor| ancestor.join(".git").exists())
        .unwrap_or(cwd)
        .to_path_buf()
}

pub(crate) fn discover_from_roots(
    user_root: Option<&Path>,
    project_root: &Path,
    body_mode: BodyMode<'_>,
) -> Result<Vec<SkillDocument>, String> {
    let mut skills = BTreeMap::new();
    let mut bytes = Vec::new();
    if let Some(root) = user_root {
        insert_root(&mut skills, root, SkillSource::User, body_mode, &mut bytes)?;
    }
    insert_root(
        &mut skills,
        project_root,
        SkillSource::Project,
        body_mode,
        &mut bytes,
    )?;
    if skills.len() > MAX_SKILLS {
        return Err(format!(
            "skill discovery found {} skills; maximum is {MAX_SKILLS}",
            skills.len()
        ));
    }
    Ok(skills.into_values().collect())
}

fn could_be_skill_directory(entry: &fs::DirEntry) -> bool {
    // A known non-directory cannot contain SKILL.md. Preserve links and
    // unknown types for the existing is_dir and canonical-path checks.
    !entry
        .file_type()
        .is_ok_and(|kind| !kind.is_dir() && !kind.is_symlink())
}

fn ordered_candidate_names(entries: fs::ReadDir) -> io::Result<Vec<PathBuf>> {
    let mut candidates = Vec::new();
    for entry in entries {
        let entry = entry?;
        if could_be_skill_directory(&entry) {
            candidates.push(PathBuf::from(entry.file_name()));
        }
    }
    candidates.sort();
    Ok(candidates)
}

fn insert_root(
    skills: &mut BTreeMap<String, SkillDocument>,
    root: &Path,
    source: SkillSource,
    body_mode: BodyMode<'_>,
    bytes: &mut Vec<u8>,
) -> Result<(), String> {
    let entries = match fs::read_dir(root) {
        Ok(entries) => entries,
        Err(error) if error.kind() == io::ErrorKind::NotFound => return Ok(()),
        Err(error) => {
            return Err(format!(
                "failed to read {} skills root {}: {error}",
                source.as_str(),
                root.display()
            ));
        }
    };
    let canonical_root = root
        .canonicalize()
        .map_err(|error| format!("failed to resolve skills root {}: {error}", root.display()))?;
    let candidates = ordered_candidate_names(entries).map_err(|error| {
        format!(
            "failed to enumerate skills root {}: {error}",
            root.display()
        )
    })?;

    let mut directory = PathBuf::new();
    for name in candidates {
        directory.clear();
        directory.push(root);
        directory.push(name);
        if !directory.is_dir() {
            continue;
        }
        let path = directory.join("SKILL.md");
        let Some(size_hint) = skill_file_size(&path) else {
            continue;
        };
        let canonical_path = path
            .canonicalize()
            .map_err(|error| format!("failed to resolve {}: {error}", path.display()))?;
        if !canonical_path.starts_with(&canonical_root) {
            return Err(format!(
                "skill file escapes its {} root: {}",
                source.as_str(),
                path.display()
            ));
        }
        let directory_name = directory
            .file_name()
            .and_then(|name| name.to_str())
            .ok_or_else(|| format!("skill directory name is not UTF-8: {}", directory.display()))?;
        let document = parse_skill_file(
            canonical_path,
            directory_name,
            source,
            body_mode,
            size_hint,
            bytes,
        )?;
        // Each source is scanned once, user before project. The selected
        // document already records both the root identity and duplicate path.
        match skills.entry(document.name.clone()) {
            Entry::Occupied(entry) if entry.get().source == source => {
                return Err(format!(
                    "duplicate skill name '{}' in {} and {}",
                    document.name,
                    entry.get().path.display(),
                    document.path.display()
                ));
            }
            Entry::Occupied(mut entry) => {
                entry.insert(document);
            }
            Entry::Vacant(entry) => {
                entry.insert(document);
            }
        }
    }
    Ok(())
}

fn skill_file_size(path: &Path) -> Option<u64> {
    // This replaces the same metadata lookup as Path::is_file(); a stale
    // size only affects the reservation, never the read or its validation.
    let metadata = path.metadata().ok()?;
    metadata.is_file().then_some(metadata.len())
}

fn parse_skill_file(
    path: PathBuf,
    directory_name: &str,
    source: SkillSource,
    body_mode: BodyMode<'_>,
    size_hint: u64,
    bytes: &mut Vec<u8>,
) -> Result<SkillDocument, String> {
    let mut file = fs::File::open(&path)
        .map_err(|error| format!("failed to open {}: {error}", path.display()))?;
    if bytes.capacity() > MAX_SKILL_FILE_BYTES as usize {
        *bytes = Vec::new();
    }
    bytes.clear();
    let mut limited = file.by_ref().take(MAX_SKILL_FILE_BYTES + 1);
    // A successful document's name must equal its directory name. Only
    // that selected document needs to retain the instruction body.
    let keep_body = body_mode.includes(directory_name);
    let (bytes_read, tail_utf8) = if keep_body {
        if size_hint >= REUSE_BODY_BYTES as u64 {
            // Include the overflow probe; an exact-cap file doesn't need
            // a geometric allocation just to detect EOF.
            bytes.reserve_exact(size_hint.min(MAX_SKILL_FILE_BYTES) as usize + 1);
        }
        limited.read_to_end(bytes).map(|count| (count, true))
    } else {
        read_skill_metadata(BufReader::new(limited), bytes)
    }
    .map_err(|error| format!("failed to read {}: {error}", path.display()))?;
    if bytes_read as u64 > MAX_SKILL_FILE_BYTES {
        return Err(format!(
            "skill file exceeds {MAX_SKILL_FILE_BYTES} bytes: {}",
            path.display()
        ));
    }
    let invalid_utf8 = || format!("skill file is not UTF-8: {}", path.display());
    if !tail_utf8 {
        return Err(invalid_utf8());
    }
    // A large selected skill can keep the bytes already read. Catalog and
    // small selections continue to reuse their caller's compact scratch buffer.
    let content = if keep_body && bytes.len() >= REUSE_BODY_BYTES {
        Cow::Owned(String::from_utf8(std::mem::take(bytes)).map_err(|error| {
            *bytes = error.into_bytes();
            invalid_utf8()
        })?)
    } else {
        Cow::Borrowed(std::str::from_utf8(bytes).map_err(|_| invalid_utf8())?)
    };
    let (yaml, body) = split_frontmatter(&content)
        .map_err(|error| format!("invalid {}: {error}", path.display()))?;
    let frontmatter: SkillFrontmatter = serde_yaml::from_str(yaml)
        .map_err(|error| format!("invalid YAML frontmatter in {}: {error}", path.display()))?;
    validate_name(&frontmatter.name)?;
    if frontmatter
        .compatibility
        .as_ref()
        .is_some_and(|value| value.is_empty() || value.chars().nth(500).is_some())
    {
        return Err("invalid skill compatibility field".into());
    }
    if frontmatter.name != directory_name {
        return Err(format!(
            "skill name '{}' must match directory '{}': {}",
            frontmatter.name,
            directory_name,
            path.display()
        ));
    }
    let description = frontmatter.description.trim();
    if description.is_empty() {
        return Err(format!(
            "skill description must not be empty: {}",
            path.display()
        ));
    }
    if description
        .chars()
        .nth(MAX_DESCRIPTION_CHARACTERS)
        .is_some()
    {
        return Err(format!(
            "skill description exceeds {MAX_DESCRIPTION_CHARACTERS} characters: {}",
            path.display()
        ));
    }
    let body = if keep_body {
        let left = body.trim_start();
        let start = content.len() - left.len();
        let end = start + left.trim_end().len();
        match content {
            Cow::Owned(mut text) if end - start >= text.len() / 2 => {
                text.truncate(end);
                text.drain(..start);
                text.shrink_to_fit();
                text
            }
            // A large header or padding must not pin a mostly empty buffer.
            content => content[start..end].to_owned(),
        }
    } else {
        String::new()
    };
    Ok(SkillDocument {
        id: frontmatter.name.clone(),
        enabled: true,
        name: frontmatter.name,
        description: if description.len() == frontmatter.description.len() {
            frontmatter.description
        } else {
            description.to_owned()
        },
        body,
        path,
        source,
    })
}

/// Keep the header but validate the whole file, including an omitted body.
fn read_skill_metadata(
    mut reader: impl BufRead,
    header: &mut Vec<u8>,
) -> io::Result<(usize, bool)> {
    reader.read_until(b'\n', header)?;
    if header.as_slice() != b"---\n" && header.as_slice() != b"---\r\n" {
        // Let the shared parser diagnose malformed frontmatter after the
        // original whole-file size and UTF-8 checks.
        reader.read_to_end(header)?;
        return Ok((header.len(), true));
    }
    loop {
        let start = header.len();
        if reader.read_until(b'\n', header)? == 0 {
            // Preserve the legacy closing-marker-at-EOF fallback.
            return Ok((header.len(), true));
        }
        if closes_frontmatter(&header[start..]) {
            let (tail_len, tail_utf8) = read_utf8_tail(reader)?;
            return Ok((header.len() + tail_len, tail_utf8));
        }
    }
}

fn closes_frontmatter(line: &[u8]) -> bool {
    let end = line
        .iter()
        .rposition(|byte| !matches!(byte, b'\r' | b'\n'))
        .map_or(0, |index| index + 1);
    &line[..end] == b"---"
}

fn read_utf8_tail(mut reader: impl Read) -> io::Result<(usize, bool)> {
    let mut buffer = [0; 8192 + 3];
    let mut carry = 0;
    let mut count = 0;
    let mut valid = true;
    loop {
        let read = match reader.read(&mut buffer[carry..]) {
            Ok(0) => return Ok((count, valid && carry == 0)),
            Ok(read) => read,
            Err(error) if error.kind() == io::ErrorKind::Interrupted => continue,
            Err(error) => return Err(error),
        };
        count += read;
        // Keep reading even past invalid UTF-8, so overflow/I/O errors
        // still take precedence over the UTF-8 diagnostic.
        if !valid {
            continue;
        }
        let end = carry + read;
        carry = 0;
        if let Err(error) = std::str::from_utf8(&buffer[..end]) {
            if error.error_len().is_some() {
                valid = false;
            } else {
                let start = error.valid_up_to();
                buffer.copy_within(start..end, 0);
                carry = end - start;
            }
        }
    }
}

fn split_frontmatter(content: &str) -> Result<(&str, &str), &'static str> {
    let opening_len = if content.starts_with("---\n") {
        4
    } else if content.starts_with("---\r\n") {
        5
    } else {
        return Err("missing opening YAML frontmatter marker");
    };
    let remainder = &content[opening_len..];
    let mut offset = opening_len;
    for line in remainder.split_inclusive('\n') {
        if closes_frontmatter(line.as_bytes()) {
            let yaml = &content[opening_len..offset];
            let body = &content[offset + line.len()..];
            return Ok((yaml, body));
        }
        offset += line.len();
    }
    if remainder.ends_with("---") {
        return Ok((&content[opening_len..content.len() - 3], ""));
    }
    Err("missing closing YAML frontmatter marker")
}

fn validate_name(name: &str) -> Result<(), String> {
    if name.is_empty() || name.len() > 64 || name.contains("--") {
        return Err("skill name must contain 1..=64 ASCII characters".to_owned());
    }
    let bytes = name.as_bytes();
    if !bytes[0].is_ascii_alphanumeric() || !bytes[bytes.len() - 1].is_ascii_alphanumeric() {
        return Err(format!(
            "invalid skill name '{name}': first and last characters must be alphanumeric"
        ));
    }
    if !bytes
        .iter()
        .all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit() || *byte == b'-')
    {
        return Err(format!(
            "invalid skill name '{name}': use lowercase ASCII letters, digits, and hyphens"
        ));
    }
    Ok(())
}


}

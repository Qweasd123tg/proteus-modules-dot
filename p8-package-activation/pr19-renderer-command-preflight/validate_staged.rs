pub(crate) fn validate_staged(dir: &Path) -> Result<()> {
    let manifest = super::manifest::load(dir)?;
    let program = &manifest.command[0];
    let relative = Path::new(program);
    if !program.contains('/')
        || relative.is_absolute()
        || relative
            .components()
            .any(|part| part == Component::ParentDir)
    {
        return Ok(());
    }
    let executable = dir.join(relative);
    ensure!(
        executable.is_file(),
        "В пакете отсутствует обычный файл команды `{program}`"
    );
    let executable = CString::new(executable.as_os_str().as_bytes())?;
    // SAFETY: the pathname is NUL-terminated and lives for the access check.
    let has_execute_access = unsafe {
        libc::faccessat(libc::AT_FDCWD, executable.as_ptr(), libc::X_OK, libc::AT_EACCESS) == 0
    };
    ensure!(
        has_execute_access,
        "Файл команды `{program}` в пакете не исполняемый"
    );
    Ok(())
}


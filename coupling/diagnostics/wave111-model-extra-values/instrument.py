from pathlib import Path
p=Path("diagnostic/sdk/src/lib.rs"); s=p.read_text()
if "FIXTURE_SETTING_COMPARISONS" not in s:
    p.write_text(s+"""
pub static FIXTURE_SETTING_COMPARISONS: std::sync::atomic::AtomicUsize =
    std::sync::atomic::AtomicUsize::new(0);
""")
p=Path("diagnostic/sdk/src/host.rs"); s=p.read_text()
old='''            .find(|(setting, _)| setting.str("id") == id)
'''
new='''            .find(|(setting, _)| {
                if id.starts_with("fixture-") {
                    crate::FIXTURE_SETTING_COMPARISONS.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                }
                setting.str("id") == id
            })
'''
if "FIXTURE_SETTING_COMPARISONS" not in s:
    assert s.count(old)==1
    p.write_text(s.replace(old,new))

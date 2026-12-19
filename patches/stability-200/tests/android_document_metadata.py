"""Exercise the exact file-import branches with a JVM and Android API doubles.

Run with BEFORE/gpui-lab/Platform.java and AFTER/gpui-lab/Platform.java.
"""
from pathlib import Path
import subprocess
import sys
import tempfile


def file_branch(source, method):
    start = source.index("    static void result(")
    exclude = source.index("                if (kind!=PICK_FILE)", start)
    choose = source.index("                android.net.Uri uri=", exclude)
    end = source.index("    /** Keep backing storage", choose)
    return (source[start:exclude] + source[choose:end]).replace("void result(", f"void {method}(", 1)


def reader(source):
    start = source.index("    private static byte[] readDocument(")
    return source[start:source.rfind("}")].rstrip() + "\n"


before, after = [Path(name).read_text(encoding="utf-8") for name in sys.argv[1:3]]
assert reader(before) == reader(after)
fixture = Path(__file__).with_name("android_document_metadata.java.in").read_text(encoding="utf-8")
with tempfile.TemporaryDirectory(prefix="proteus-android-file-fixture-") as directory:
    java_file = Path(directory) / "Fixture.java"
    java_file.write_text(fixture.replace("@PLATFORM_FILE_PATHS@", file_branch(before, "resultOld")
                                     + file_branch(after, "resultNew") + reader(after)), encoding="utf-8")
    result = subprocess.run(["java", str(java_file)], text=True, capture_output=True, timeout=20, check=True)
    assert "ANDROID_DOCUMENT_METADATA_JVM_CASES=30;" in result.stdout, result
    print(result.stdout, end="")

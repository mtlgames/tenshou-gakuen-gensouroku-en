"""The game's executable: assemble the engine patch (asm/vwf.asm) into SLPM_655.98."""
import subprocess
from pathlib import Path

import font

ROOT = Path(__file__).resolve().parents[1]
ARMIPS = ROOT / "tools/armips/armips.exe"
NAME = "SLPM_655.98"


def assemble(elf, work):
    """The original executable's bytes -> patched bytes. work: folder for the temporary files."""
    work.mkdir(parents=True, exist_ok=True)
    source, out, widths = work / "exe.in", work / "exe.out", work / "widths.bin"
    source.write_bytes(elf)
    widths.write_bytes(bytes(font.widths()))
    names = [a for k, p in (("IN", source), ("OUT", out), ("WIDTH_FILE", widths))
             for a in ("-strequ", k, p.resolve().as_posix())]
    run = subprocess.run([ARMIPS, "asm/vwf.asm", *names], capture_output=True, text=True, cwd=ROOT)
    if run.returncode or "warning" in run.stdout:
        raise SystemExit(run.stdout + run.stderr)
    data = out.read_bytes()
    assert len(data) == len(elf), "the patch changed the size of the executable"
    return data

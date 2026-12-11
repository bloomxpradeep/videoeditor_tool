"""Run an AE build script with a JSON config, then render a comp with aerender. No paid calls.

usage:
  python3 ae_run.py <workdir> end_screen [--render]
      reads work/graphics/end_screen.json, builds work/graphics/end_screen.aep,
      --render -> work/graphics/end_screen_v<N>.mp4 (a new name each time: AE keeps imported files locked)

House gotchas handled here: AE 2027 DoScript always returns 0, so a wrapper .jsx writes the result to a file;
osascript runs `with timeout of 600 seconds`; aerender is waited on by PID with a max-time cap (never by log text);
the output is checked with ffprobe. Check `df -h` if aerender fails with 9988 (full disk).
Windows: AfterFX.exe -r <wrapper.jsx> (Program Files/Adobe/Adobe After Effects 20NN/Support Files), then the same
result-file wait (max 11 min) and aerender.exe from the same folder.
"""
import glob, json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import magnific as M  # noqa: E402


WIN = os.name == "nt"


def ae_app():
    """macOS: the "Adobe After Effects 20NN.app" bundle (not "...Render Engine.app", which has no DoScriptFile).
    Windows: .../Adobe After Effects 20NN/Support Files/AfterFX.exe. The newest version wins."""
    if WIN:
        roots = {os.environ.get("ProgramW6432", r"C:\Program Files"), os.environ.get("ProgramFiles", r"C:\Program Files")}
        apps = sorted(p for r in roots for p in glob.glob(os.path.join(r, "Adobe", "Adobe After Effects 20[0-9][0-9]",
                                                                          "Support Files", "AfterFX.exe")))
        if not apps:
            raise SystemExit(r"After Effects not found in C:\Program Files\Adobe")
        return apps[-1]
    apps = sorted(glob.glob("/Applications/Adobe After Effects 20[0-9][0-9]/Adobe After Effects 20[0-9][0-9].app"))
    if not apps:
        raise SystemExit("After Effects not found in /Applications")
    return apps[-1]


def run_jsx(wd, jsx, cfg_path):
    an = os.path.join(wd, "work", "analysis")
    os.makedirs(an, exist_ok=True)
    result = os.path.join(an, "ae_result.txt")
    if os.path.exists(result):
        os.remove(result)
    wrapper = os.path.join(an, "ae_wrapper.jsx")
    js = lambda s: json.dumps(s)  # noqa: E731 - JSON string literal is a valid ES3 string literal
    open(wrapper, "w").write(
        f"var AI_AD_CFG = {js(cfg_path)}; var r;\n"
        f"try {{ r = $.evalFile(new File({js(jsx)})); }} catch (e) {{ r = 'EXC ' + e.toString() + ' line ' + e.line; }}\n"
        f"var f = new File({js(result)}); f.open('w'); f.write(String(r)); f.close();\n")
    if WIN:
        # -r hands the script to the running AE (or starts AE); it may return before the script ends, or keep running
        # as AE itself, so wait on the result file instead, with a max-time cap.
        proc = subprocess.Popen([ae_app(), "-r", wrapper], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        wait_s = 660
    else:
        app = os.path.basename(ae_app()).replace(".app", "")
        osa = f'with timeout of 600 seconds\ntell application "{app}" to DoScriptFile "{wrapper}"\nend timeout'
        p = subprocess.run(["osascript", "-e", osa], capture_output=True, text=True, timeout=660)
        if p.returncode != 0:
            print("osascript:", p.stderr.strip())
        proc, wait_s = None, 60  # result is written at the end of the script; allow a short lag
    for _ in range(wait_s):
        if os.path.exists(result):
            break
        if proc is not None and proc.poll() not in (None, 0) and _ > 30:
            break  # AfterFX.exe failed to start
        time.sleep(1)
    r = open(result).read() if os.path.exists(result) else "no result file (AE did not run the script?)"
    print("AE:", r)
    if not r.startswith("ok"):
        raise SystemExit(1)


def render(wd, aep, comp, base):
    n = 1
    while os.path.exists(f"{base}_v{n}.mp4"):
        n += 1
    out = f"{base}_v{n}.mp4"
    aer = os.path.join(os.path.dirname(ae_app()), "aerender.exe" if WIN else "aerender")
    log = open(os.path.join(wd, "work", "analysis", f"aerender_{os.path.basename(base)}.log"), "w")
    p = subprocess.Popen([aer, "-project", aep, "-comp", comp, "-output", out], stdout=log, stderr=subprocess.STDOUT)
    try:
        p.wait(timeout=1800)
    except subprocess.TimeoutExpired:
        p.kill()
        raise SystemExit("aerender ran over 30 min; killed")
    if not os.path.exists(out) or M.duration(out) <= 0:
        raise SystemExit(f"aerender wrote no usable {os.path.relpath(out, wd)}; see work/analysis/aerender_*.log (and df -h)")
    print(f"rendered {os.path.relpath(out, wd)} ({M.duration(out):.2f}s)")
    return out


def main():
    wd = M.workdir_arg()
    what = sys.argv[2] if len(sys.argv) > 2 else ""
    if what != "end_screen":
        raise SystemExit(__doc__)
    g = os.path.join(wd, "work", "graphics")
    cfg_path = os.path.join(g, "end_screen.json")
    cfg = json.load(open(cfg_path))
    cfg.setdefault("out_aep", os.path.join(g, "end_screen.aep"))
    json.dump(cfg, open(cfg_path, "w"), indent=2, ensure_ascii=False)
    run_jsx(wd, os.path.join(HERE, "end_screen.jsx"), cfg_path)
    if "--render" in sys.argv:
        render(wd, cfg["out_aep"], "END_SCREEN", os.path.join(g, "end_screen"))


if __name__ == "__main__":
    main()

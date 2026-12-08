"""Assemble the browser demo: inline the trained model and the JS modules into
demo/src/page.html, producing demo/index.html (standalone page) and, when
--artifact PATH is given, a body-only copy for publishing as an Artifact."""
import argparse, json, os

HERE = os.path.dirname(os.path.abspath(__file__))

def build(model_path, artifact_path=None):
    with open(model_path) as fh:
        model = json.load(fh)
    targets = json.load(open(os.path.join(HERE, "mcu", "targets.json")))
    js = {k: open(os.path.join(HERE, "demo", "js", f"{k}.js")).read() for k in ("synth", "features", "mlp")}
    page = open(os.path.join(HERE, "demo", "src", "page.html")).read()
    rig = open(os.path.join(HERE, "demo", "src", "rig.svg")).read()
    page = page.replace("{{RIG_SVG}}", rig)
    with open(os.path.join(HERE, "demo", "rig.svg"), "w") as fh:   # static copy for the README
        fh.write(rig)
    page = (page.replace("{{MODEL_JSON}}", json.dumps(model, separators=(",", ":")))
                .replace("{{SYNTH_JS}}", js["synth"]).replace("{{FEATURES_JS}}", js["features"])
                .replace("{{MLP_JS}}", js["mlp"])
                .replace("{{TARGETS_JSON}}", json.dumps(targets, separators=(",", ":")))
                .replace("{{REAL_JSON}}", open(os.path.join(HERE, "demo", "sounds", "real.json")).read()))
    head, body = page.split("<!-- /head -->", 1)
    standalone = ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
                  "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
                  f"{head}</head>\n<body>{body}</body>\n</html>\n")
    out = os.path.join(HERE, "demo", "index.html")
    with open(out, "w") as fh:
        fh.write(standalone)
    print(f"wrote {out} ({len(standalone) / 1024:.0f} KB)")
    if artifact_path:
        with open(artifact_path, "w") as fh:
            fh.write(page)
        print(f"wrote {artifact_path}")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", default=os.path.join(HERE, "models", "mlp.json"))
    ap.add_argument("--artifact", default=None)
    a = ap.parse_args()
    build(a.model, a.artifact)

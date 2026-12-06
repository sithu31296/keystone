"""keystone-models: install the feed-forward models of the paper, which are not on PyPI.

    keystone-models list                 # the models and whether each is installed
    keystone-models install pi3x dvlt    # or: keystone-models install all
    keystone-models install all --dry-run

Each model is installed from GitHub with pip --no-deps, so it leaves torch and the other packages of the
environment as they are, plus the PyPI packages the model needs that keystone_sfm does not install itself.
"""

import argparse
import importlib.util
import subprocess
import sys

# name: (pip source, module the wrapper imports, extra PyPI packages, note printed after installing)
MODELS = {
    "pi3x": ("git+https://github.com/yyfz/Pi3.git", "pi3", [], None),
    "vggt_omega": ("git+https://github.com/facebookresearch/vggt-omega.git", "vggt_omega", [],
                   "VGGT-Omega needs its weights by hand: request access on https://huggingface.co/facebook/VGGT-Omega "
                   "and save vggt_omega_1b_512.pt in checkpoints/ (relative to where you run keystone)."),
    "vggt_mu": ("git+https://github.com/davnords/vggt-mu.git", "vggtmu", [], None),
    "solv3r": ("git+https://github.com/ubc-vision/solv3r.git", "solv3r", [], None),
    "dvlt": ("git+https://github.com/nv-tlabs/dvlt.git", "dvlt",
             ["hydra-core", "omegaconf", "pydantic", "open3d", "plotly", "accelerate"], None),
}
ALIASES = {"pi3x_calib": "pi3x", "solv3r_streaming": "solv3r"}  # Same package as the model they map to.
MODULES = {"hydra-core": "hydra"}  # Extra packages whose module has another name.
# Extra packages that pip cannot install everywhere, installed on their own, with the way out printed if pip fails.
FALLBACKS = {"open3d": "open3d's pip wheels need glibc 2.31 or newer; install it with conda instead: "
                       "conda install -c conda-forge open3d"}


def installed(name):
    return importlib.util.find_spec(MODELS[name][1]) is not None


def missing_extras(name):
    """The extra PyPI packages of a model that are not installed."""
    return [package for package in MODELS[name][2] if importlib.util.find_spec(MODULES.get(package, package)) is None]


def resolve(names):
    """Model names (aliases mapped, "all" expanded, duplicates dropped) in the order given."""
    resolved = []
    for name in names:
        for model in (MODELS if name == "all" else [ALIASES.get(name, name)]):
            if model not in MODELS:
                raise SystemExit(f"Unknown model {name!r}; choose from {', '.join(MODELS)}, all")
            if model not in resolved:
                resolved.append(model)
    return resolved


def commands(name):
    """The pip commands that install a model, each with the message printed if it fails (None: stop)."""
    source, _, extras, _ = MODELS[name]
    pip = [sys.executable, "-m", "pip", "install"]
    plain = [package for package in extras if package not in FALLBACKS]
    return ([(pip + [source, "--no-deps"], None)] + ([(pip + plain, None)] if plain else [])
            + [(pip + [package], FALLBACKS[package]) for package in extras if package in FALLBACKS])


def main(argv=None):
    """The keystone-models command."""
    parser = argparse.ArgumentParser(prog="keystone-models", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    subparsers = parser.add_subparsers(dest="action", required=True)
    subparsers.add_parser("list", help="List the models and whether each is installed")
    install = subparsers.add_parser("install", help="Install models from GitHub")
    install.add_argument("models", nargs="+", metavar="MODEL", help=f"{', '.join(MODELS)} or all")
    install.add_argument("--dry-run", action="store_true", help="Print the pip commands without running them")
    args = parser.parse_args(argv)

    if args.action == "list":
        for name, (source, *_) in MODELS.items():
            aliases = [alias for alias, model in ALIASES.items() if model == name]
            label = name + (f" ({', '.join(aliases)})" if aliases else "")
            missing = missing_extras(name)
            status = ("not installed" if not installed(name) else
                      f"needs {', '.join(missing)}" if missing else "installed")
            print(f"{label:<30} {status:<14} {source}")
        return
    failed = []
    for name in resolve(args.models):
        for command, fallback in commands(name):
            print(" ".join(command), flush=True)
            if args.dry_run:
                continue
            if fallback is None:
                subprocess.run(command, check=True)
            elif subprocess.run(command).returncode != 0:
                failed.append(f"{name}: {fallback}")
        if MODELS[name][3]:
            print(f"Note: {MODELS[name][3]}")
    if failed:
        raise SystemExit("Not installed:\n" + "\n".join(failed))


if __name__ == "__main__":
    main()

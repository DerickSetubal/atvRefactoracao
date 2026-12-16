"""Static project checks for documented controls and build instructions."""

import re
import shutil
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def read(relative_path):
    return (ROOT / relative_path).read_text(encoding="utf-8")


def line_number(text, needle):
    position = text.find(needle)
    return text.count("\n", 0, position) + 1 if position >= 0 else 1


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    findings = []

    def report(level, title, detail, relative_path, source, needle):
        location = f"{relative_path}:{line_number(source, needle)}"
        findings.append((level, title, detail, location))

    readme = read("README.md")
    makefile = read("Makefile")
    cargo_manifest = read("host_renderer/Cargo.toml")
    cargo_lock = read("host_renderer/Cargo.lock")
    renderer = read("host_renderer/src/main.rs")

    input_match = re.search(
        r"let bit = match event\.physical_key\s*\{(.*?)\n\s*\};",
        renderer,
        re.DOTALL,
    )
    input_block = input_match.group(1) if input_match else ""
    required_bindings = {
        "KeyA": "INPUT_LEFT",
        "ArrowLeft": "INPUT_LEFT",
        "KeyD": "INPUT_RIGHT",
        "ArrowRight": "INPUT_RIGHT",
        "Space": "INPUT_JUMP",
        "ArrowUp": "INPUT_JUMP",
        "KeyW": "INPUT_ASCEND",
        "KeyJ": "INPUT_ATTACK",
        "KeyK": "INPUT_PARRY",
    }
    missing_bindings = [
        f"{key} -> {binding}"
        for key, binding in required_bindings.items()
        if not re.search(
            rf"KeyCode::{re.escape(key)}\)?\s*=>\s*ffi::{binding}\b",
            input_block,
        )
    ]
    other_documented_keys = ("KeyE", "KeyI", "Tab", "KeyH", "KeyC", "KeyM", "KeyR")
    missing_handlers = [
        key for key in other_documented_keys if f"KeyCode::{key}" not in renderer
    ]
    if missing_bindings or missing_handlers:
        detail = []
        if missing_bindings:
            detail.append("mapeamentos ausentes: " + ", ".join(missing_bindings))
        if missing_handlers:
            detail.append("teclas sem handler: " + ", ".join(missing_handlers))
        report(
            "ALTA",
            "Controles do README não estão conectados ao renderer",
            "; ".join(detail)
            + ". A barra de espaço também é usada para alternar a câmera, não para pular.",
            "host_renderer/src/main.rs",
            renderer,
            "let bit = match event.physical_key",
        )

    targets = set(
        re.findall(r"^([A-Za-z0-9_-]+)\s*:", makefile, flags=re.MULTILINE)
    )
    if re.search(r"\bmake\s+art\b", readme) and "art" not in targets:
        report(
            "MÉDIA",
            "README referencia alvo make inexistente",
            "`make art` é documentado, mas não existe no Makefile.",
            "Makefile",
            makefile,
            ".PHONY",
        )

    if "libsdl2" in readme.lower() and not re.search(
        r"\bsdl2\b", cargo_manifest + cargo_lock, flags=re.IGNORECASE
    ):
        report(
            "MÉDIA",
            "Dependência SDL2 não consta nos manifests Rust",
            "O README cita libSDL2/libsdl2-dev; Cargo.toml e Cargo.lock não declaram SDL2.",
            "host_renderer/Cargo.toml",
            cargo_manifest,
            "[dependencies]",
        )

    print(f"Auditoria estática: {ROOT}")
    if findings:
        for level, title, detail, location in findings:
            print(f"[{level}] {title} ({location})")
            print(f"  {detail}")
    else:
        print("[OK] Nenhuma inconsistência detectada nos checks configurados.")

    missing_tools = [name for name in ("go", "cargo", "node", "bash") if not shutil.which(name)]
    if missing_tools:
        print("[INFO] Ferramentas ausentes neste ambiente: " + ", ".join(missing_tools))
        print("[INFO] Builds e testes dessas toolchains não foram executados.")
    else:
        print("[INFO] Go, Cargo, Node.js e Bash estão disponíveis.")

    print(f"Resultado: {len(findings)} achado(s).")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())

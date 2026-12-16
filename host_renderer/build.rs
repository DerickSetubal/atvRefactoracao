use std::path::PathBuf;

fn main() {
    let manifest_dir = PathBuf::from(std::env::var("CARGO_MANIFEST_DIR").unwrap());
    let build_dir = manifest_dir
        .join("../build")
        .canonicalize()
        .unwrap_or_else(|_| manifest_dir.join("../build"));

    println!("cargo:rustc-link-search=native={}", build_dir.display());
    println!("cargo:rustc-link-lib=dylib=simcore");

    #[cfg(target_os = "linux")]
    println!("cargo:rustc-link-arg=-Wl,-rpath,$ORIGIN/../../../build:$ORIGIN");

    #[cfg(target_os = "macos")]
    println!("cargo:rustc-link-arg=-Wl,-rpath,{}", build_dir.display());

    println!("cargo:rerun-if-changed=../build/libsimcore.so");
    println!("cargo:rerun-if-changed=../build/libsimcore.dylib");
}

#[allow(dead_code)]
#[path = "../src/ffi.rs"]
mod ffi;

use ffi::{EntitySnapshot, SimInit, SimStep, MAX_ENTITIES};
use std::hint::black_box;
use std::mem::{align_of, offset_of, size_of};
use std::ptr;
use std::time::Instant;

const DT: f32 = 1.0 / 60.0;

fn verify_layout() {
    assert_eq!(size_of::<EntitySnapshot>(), 32);
    assert_eq!(align_of::<EntitySnapshot>(), 4);

    assert_eq!(offset_of!(EntitySnapshot, x), 0);
    assert_eq!(offset_of!(EntitySnapshot, y), 4);
    assert_eq!(offset_of!(EntitySnapshot, z), 8);
    assert_eq!(offset_of!(EntitySnapshot, vx), 12);
    assert_eq!(offset_of!(EntitySnapshot, vy), 16);
    assert_eq!(offset_of!(EntitySnapshot, state), 20);
    assert_eq!(offset_of!(EntitySnapshot, flags), 24);
    assert_eq!(offset_of!(EntitySnapshot, hp), 28);

    println!("PONS_LAYOUT_PASS");
}

fn verify_finite(batch: &[EntitySnapshot]) {
    for entity in batch {
        for value in [entity.x, entity.y, entity.z, entity.vx, entity.vy] {
            assert!(value.is_finite());
        }
    }
}

fn step(batch: &mut [EntitySnapshot], input: u32) -> usize {
    let capacity = i32::try_from(batch.len()).unwrap();

    // SAFETY:
    // Buffer valido, alinhado e gravavel.
    // A capacidade corresponde ao slice fornecido.
    // Chamadas serializadas neste teste.
    let n = unsafe { SimStep(input, DT, batch.as_mut_ptr(), capacity) };

    assert!(n >= 0);
    assert!(n <= capacity);

    n as usize
}

#[test]
fn native_ffi_contract() {
    verify_layout();

    unsafe { SimInit() };

    let mut batch = [EntitySnapshot::default(); MAX_ENTITIES];

    // Argumentos invalidos previstos pelo contrato.
    unsafe {
        assert_eq!(SimStep(0, DT, ptr::null_mut(), 256), 0);

        assert_eq!(SimStep(0, DT, batch.as_mut_ptr(), 0), 0);

        assert_eq!(SimStep(0, DT, batch.as_mut_ptr(), -1), 0);
    }

    println!("PONS_INVALID_ARGUMENTS_PASS");

    // Snapshot inicial.
    let n = step(&mut batch, 0);

    assert!(n > 0);
    verify_finite(&batch[..n]);

    println!("PONS_ENTITY_COUNT: {n}");

    // Canary: verificar escritas alem da capacidade logica.
    let sentinel = EntitySnapshot {
        hp: i32::MIN,
        flags: u32::MAX,
        ..Default::default()
    };

    for cap in [1usize, 4, 16, 32, 64, MAX_ENTITIES] {
        unsafe { SimInit() };

        batch.fill(sentinel);

        let n = step(&mut batch[..cap], 0);
        verify_finite(&batch[..n]);

        for item in &batch[cap..] {
            assert_eq!(
                bytemuck::bytes_of(item),
                bytemuck::bytes_of(&sentinel),
                "Write beyond logical capacity: {cap}"
            );
        }

        println!("PONS_CAPACITY_PASS: {cap}, returned={n}");
    }

    // Benchmark nativo: Go + C ABI + consumidor Rust.
    const ITERATIONS: usize = 100_000;
    const ROUNDS: usize = 10;

    let mut samples = Vec::with_capacity(ROUNDS);

    for round in 0..ROUNDS {
        unsafe { SimInit() };

        // Warmup.
        for _ in 0..1000 {
            black_box(step(&mut batch, 0));
        }

        let start = Instant::now();

        for _ in 0..ITERATIONS {
            black_box(step(&mut batch, 0));
        }

        let elapsed = start.elapsed();

        let ns = elapsed.as_nanos() as f64 / ITERATIONS as f64;

        samples.push(ns);

        println!("PONS_ROUND_{}: {:.2} ns/op", round + 1, ns);
    }

    let mean = samples.iter().sum::<f64>() / samples.len() as f64;

    samples.sort_by(f64::total_cmp);

    let median = (samples[4] + samples[5]) / 2.0;

    println!("PONS_MEAN_NS: {:.2}", mean);
    println!("PONS_MEDIAN_NS: {:.2}", median);
    println!("PONS_MIN_NS: {:.2}", samples[0]);
    println!("PONS_MAX_NS: {:.2}", samples[9]);

    println!("PONS_NATIVE_FFI_PASS");
}

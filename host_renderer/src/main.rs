// POLIGLOTA_ZERO_V1
// POLIGLOTA_CAELUM_01_V1
// POLIGLOTA_NUBES_02_V1
// POLIGLOTA_AVIS_03_V1
mod avis;
// Native atmosphere and optional integrated simulation.
mod argus;
mod argus_gpu;
mod convergence;
mod sky;
#[allow(dead_code)]
mod ffi;
use std::{sync::Arc, time::Instant};
use winit::{
    dpi::LogicalSize,
    event::{ElementState, Event, WindowEvent},
    event_loop::{ControlFlow, EventLoop},
    keyboard::{KeyCode, PhysicalKey},
    window::WindowBuilder,
};

fn main() {
    let event_loop = EventLoop::new().expect("event loop");
    let window = Arc::new(
        WindowBuilder::new()
            .with_title("POLIGLOTA-25D | AVIS REAL")
            .with_inner_size(LogicalSize::new(1280.0, 720.0))
            .build(&event_loop)
            .expect("window"),
    );
    let instance = wgpu::Instance::new(wgpu::InstanceDescriptor::default());
    let surface = instance.create_surface(window.clone()).expect("surface");
    let adapter = pollster::block_on(instance.request_adapter(&wgpu::RequestAdapterOptions {
        power_preference: wgpu::PowerPreference::HighPerformance,
        compatible_surface: Some(&surface),
        force_fallback_adapter: false,
    }))
    .expect("GPU compatível não encontrada");
    eprintln!("CAELUM GPU {:?}", adapter.get_info());
    let features = if std::env::var_os("ARGUS_GPU_OUT").is_some() {
        assert!(
            std::env::var_os("ARGUS_CASE").is_some(),
            "ARGUS_CASE required"
        );
        assert!(
            adapter.features().contains(wgpu::Features::TIMESTAMP_QUERY),
            "ARGUS_GPU_UNSUPPORTED"
        );
        wgpu::Features::TIMESTAMP_QUERY
    } else {
        wgpu::Features::empty()
    };
    let (device, queue) = pollster::block_on(adapter.request_device(
        &wgpu::DeviceDescriptor {
            label: Some("zero_device"),
            required_features: features,
            required_limits: {
                let mut limits = wgpu::Limits::downlevel_defaults();
                let supported = adapter.limits().max_texture_dimension_2d;

                assert!(
                    supported >= 3072,
                    "GPU suporta somente {} pixels",
                    supported
                );

                limits.max_texture_dimension_2d = supported.min(4096);

                eprintln!(
                    "GPU_TEXTURE_LIMIT: supported={} requested={}",
                    supported, limits.max_texture_dimension_2d
                );

                limits
            },
        },
        None,
    ))
    .expect("device");
    let mut size = window.inner_size();
    let mut config = surface
        .get_default_config(&adapter, size.width.max(1), size.height.max(1))
        .expect("surface config");
    // Keep the native surface, prefer hardware sRGB encoding.
    if let Some(format) = surface
        .get_capabilities(&adapter)
        .formats
        .into_iter()
        .find(|f| f.is_srgb())
    {
        config.format = format;
    }
    config.present_mode = wgpu::PresentMode::Fifo;
    surface.configure(&device, &config);
    let sky = sky::SkyRenderer::new(&device, config.format, config.width, config.height);
    let bird = avis::Avis::new(&device, &queue, config.format);
    let start = Instant::now();
    let mut camera_motion = true;
    let mut clouds_enabled = true;
    let mut bird_enabled = true;
    let mut camera_time = 0.0f32;
    let mut last_tick = start;
    eprintln!("AVIS_READY: assets=2 textures=2 atlas_bytes=75497472");
    let mut first_frame = true;

    let mut argus = argus::Argus::new();
    let mut gpu_probe = argus_gpu::GpuProbe::new(&device, &queue);
    let smoke = std::env::var_os("CONVERGENCE_SMOKE").is_some();
    assert!(
        !(smoke && argus.is_some()),
        "Smoke and ARGUS are separate experiments"
    );
    let integrated = std::env::var("CONVERGENCE").map_or(argus.is_none(), |v| v == "1");
    assert!(!smoke || integrated, "Smoke requires CONVERGENCE=1");
    let mut world = integrated.then(|| convergence::World::new(&device, config.format, smoke));

    if let Some(probe) = argus.as_ref() {
        clouds_enabled = probe.case & 1 != 0;
        bird_enabled = probe.case & 2 != 0;
        camera_motion = true;
    }
    window.request_redraw();
    event_loop
        .run(move |event, elwt| {
            elwt.set_control_flow(ControlFlow::Wait);
            if matches!(&event, Event::AboutToWait)
                && size.width > 0
                && size.height > 0
                && (camera_motion || world.is_some())
            {
                window.request_redraw();
            }
            if let Event::WindowEvent { window_id, event } = event {
                if window_id != window.id() {
                    return;
                }
                match event {
                    WindowEvent::CloseRequested => elwt.exit(),
                    WindowEvent::KeyboardInput { event, .. }
                        if event.state == ElementState::Pressed
                            && event.physical_key == PhysicalKey::Code(KeyCode::Escape) =>
                    {
                        elwt.exit()
                    }
                    WindowEvent::KeyboardInput { event, .. }
                        if event.state == ElementState::Pressed
                            && !event.repeat
                            && event.physical_key == PhysicalKey::Code(KeyCode::Space) =>
                    {
                        camera_motion = !camera_motion;
                        last_tick = Instant::now();
                        window.request_redraw();
                    }
                    WindowEvent::KeyboardInput { event, .. }
                        if event.state == ElementState::Pressed
                            && !event.repeat
                            && event.physical_key == PhysicalKey::Code(KeyCode::KeyN) =>
                    {
                        clouds_enabled = !clouds_enabled;
                        eprintln!("NUBES: {}", if clouds_enabled { "ON" } else { "OFF" });
                        window.request_redraw();
                    }
                    WindowEvent::KeyboardInput { event, .. }
                        if event.state == ElementState::Pressed
                            && !event.repeat
                            && event.physical_key == PhysicalKey::Code(KeyCode::KeyB) =>
                    {
                        bird_enabled = !bird_enabled;
                        eprintln!("AVIS: {}", if bird_enabled { "ON" } else { "OFF" });
                        window.request_redraw();
                    }
                    WindowEvent::Focused(false) => {
                        if let Some(w) = world.as_mut() {
                            w.clear_input();
                        }
                    }
                    WindowEvent::KeyboardInput { event, .. } => {
                        if let Some(w) = world.as_mut() {
                            let bit = match event.physical_key {
                                PhysicalKey::Code(KeyCode::ArrowLeft) => ffi::INPUT_LEFT,
                                PhysicalKey::Code(KeyCode::ArrowRight) => ffi::INPUT_RIGHT,
                                PhysicalKey::Code(KeyCode::ArrowUp) => ffi::INPUT_JUMP,
                                _ => 0,
                            };
                            if bit != 0 {
                                w.key(bit, event.state == ElementState::Pressed);
                            }
                        }
                    }
                    WindowEvent::Resized(s) => {
                        size = s;
                        if size.width > 0 && size.height > 0 {
                            config.width = size.width;
                            config.height = size.height;
                            surface.configure(&device, &config);
                            window.request_redraw();
                        }
                    }
                    WindowEvent::RedrawRequested if size.width > 0 && size.height > 0 => {
                        let argus_begin = Instant::now();
                        let frame = match surface.get_current_texture() {
                            Ok(f) => f,
                            Err(wgpu::SurfaceError::Lost | wgpu::SurfaceError::Outdated) => {
                                surface.configure(&device, &config);
                                window.request_redraw();
                                return;
                            }
                            Err(wgpu::SurfaceError::OutOfMemory) => {
                                elwt.exit();
                                return;
                            }
                            Err(_) => {
                                window.request_redraw();
                                return;
                            }
                        };
                        let argus_acquired = Instant::now();
                        let now = Instant::now();
                        if camera_motion {
                            camera_time += (now - last_tick).as_secs_f32().min(0.05);
                        }
                        last_tick = now;
                        if let Some(w) = world.as_mut() {
                            w.update(&queue, now, config.width as f32 / config.height as f32);
                        }
                        sky.update(&queue, config.width, config.height, camera_time, clouds_enabled);
                        bird.update(
                            &queue,
                            config.width as f32 / config.height as f32,
                            camera_time,
                            sky.manual_srgb,
                        );
                        let view = frame
                            .texture
                            .create_view(&wgpu::TextureViewDescriptor::default());
                        let mut encoder =
                            device.create_command_encoder(&wgpu::CommandEncoderDescriptor {
                                label: Some("caelum_frame"),
                            });
                        {
                            let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
                                label: Some("caelum_sky"),
                                color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                                    view: &view,
                                    resolve_target: None,
                                    ops: wgpu::Operations {
                                        load: wgpu::LoadOp::Clear(wgpu::Color::BLACK),
                                        store: wgpu::StoreOp::Store,
                                    },
                                })],
                                depth_stencil_attachment: None,
                                occlusion_query_set: None,
                                timestamp_writes: gpu_probe.as_ref().map(|p| p.timestamps()),
                            });
                            sky.draw(&mut pass);
                            if bird_enabled {
                                bird.draw(&mut pass);
                            }
                            if let Some(w) = world.as_ref() {
                                w.draw(&mut pass);
                            }
                        }
                        if let Some(p) = gpu_probe.as_mut() {
                            p.capture(&mut encoder);
                        }
                        queue.submit(std::iter::once(encoder.finish()));
                        let argus_submitted = Instant::now();
                        frame.present();
                        if world.as_ref().is_some_and(|w| w.smoke_done()) {
                            elwt.exit();
                        } else if world.is_some() && argus.is_none() {
                            window.request_redraw();
                        }

                        if let Some(probe) = argus.as_mut() {
                            let before = probe.sample_count();
                            let done = probe.record(
                                argus_begin,
                                argus_acquired,
                                argus_submitted,
                                Instant::now(),
                                (config.width, config.height),
                                (clouds_enabled, bird_enabled, camera_motion),
                            );
                            if let Some(p) = gpu_probe.as_mut() {
                                if probe.sample_count() > before {
                                    p.keep_latest();
                                }
                                if done {
                                    p.finish(&device);
                                }
                            }
                            if done {
                                elwt.exit();
                            } else {
                                window.request_redraw();
                            }
                        }
                        if first_frame {
                            first_frame = false;
                            eprintln!("AVIS_FIRST_FRAME_OK");
                        }
                    }
                    _ => {}
                }
            }
        })
        .expect("event loop failed");
}

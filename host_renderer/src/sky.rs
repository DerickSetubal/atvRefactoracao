use wgpu::util::DeviceExt;

pub struct SkyRenderer {
    pipeline: wgpu::RenderPipeline,
    camera_buffer: wgpu::Buffer,
    camera_group: wgpu::BindGroup,
    pub manual_srgb: f32,
}

impl SkyRenderer {
    pub fn new(device: &wgpu::Device, format: wgpu::TextureFormat, width: u32, height: u32) -> Self {
        let shader = device.create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("caelum_shader"),
            source: wgpu::ShaderSource::Wgsl(include_str!("caelum.wgsl").into()),
        });
        let manual_srgb = if format.is_srgb() { 0.0 } else { 1.0 };
        let initial_camera = [
            width as f32 / height as f32,
            0.0,
            8.0f32.to_radians(),
            manual_srgb,
            0.0,
            1.0,
            0.0,
            0.0,
        ];
        let camera_buffer = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("caelum_camera"),
            contents: bytemuck::cast_slice(&initial_camera),
            usage: wgpu::BufferUsages::UNIFORM | wgpu::BufferUsages::COPY_DST,
        });
        let camera_layout = device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
            label: Some("caelum_camera_layout"),
            entries: &[wgpu::BindGroupLayoutEntry {
                binding: 0,
                visibility: wgpu::ShaderStages::FRAGMENT,
                ty: wgpu::BindingType::Buffer {
                    ty: wgpu::BufferBindingType::Uniform,
                    has_dynamic_offset: false,
                    min_binding_size: wgpu::BufferSize::new(32),
                },
                count: None,
            }],
        });
        let camera_group = device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("caelum_camera_group"),
            layout: &camera_layout,
            entries: &[wgpu::BindGroupEntry {
                binding: 0,
                resource: camera_buffer.as_entire_binding(),
            }],
        });
        let layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
            label: Some("caelum_layout"),
            bind_group_layouts: &[&camera_layout],
            push_constant_ranges: &[],
        });
        let pipeline = device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
            label: Some("caelum_fullscreen_sky"),
            layout: Some(&layout),
            vertex: wgpu::VertexState {
                module: &shader,
                entry_point: "vs_sky",
                buffers: &[],
            },
            fragment: Some(wgpu::FragmentState {
                module: &shader,
                entry_point: "fs_sky",
                targets: &[Some(wgpu::ColorTargetState {
                    format,
                    blend: None,
                    write_mask: wgpu::ColorWrites::ALL,
                })],
            }),
            primitive: wgpu::PrimitiveState::default(),
            depth_stencil: None,
            multisample: wgpu::MultisampleState::default(),
            multiview: None,
        });
        Self {
            pipeline,
            camera_buffer,
            camera_group,
            manual_srgb,
        }
    }

    pub fn update(
        &self,
        queue: &wgpu::Queue,
        width: u32,
        height: u32,
        camera_time: f32,
        clouds_enabled: bool,
    ) {
        let camera = [
            width as f32 / height as f32,
            0.055 * (camera_time * 0.22).sin(),
            8.0f32.to_radians() + 0.035 * (camera_time * 0.15).sin(),
            self.manual_srgb,
            camera_time,
            if clouds_enabled { 1.0 } else { 0.0 },
            0.0,
            0.0,
        ];
        queue.write_buffer(&self.camera_buffer, 0, bytemuck::cast_slice(&camera));
    }

    pub fn draw<'a>(&'a self, pass: &mut wgpu::RenderPass<'a>) {
        pass.set_pipeline(&self.pipeline);
        pass.set_bind_group(0, &self.camera_group, &[]);
        pass.draw(0..3, 0..1);
    }
}

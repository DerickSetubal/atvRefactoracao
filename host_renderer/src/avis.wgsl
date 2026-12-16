// POLIGLOTA_AVIS_03_V1
// AVIS_REAL_V1
struct BirdUniform {
    view: vec4<f32>, // aspect, elapsed seconds, manual sRGB, tile inset
};
@group(0) @binding(0) var<uniform> u: BirdUniform;
@group(0) @binding(1) var atlas: texture_2d<f32>;
@group(0) @binding(2) var atlas_sampler: sampler;
@group(0) @binding(3) var normal_atlas: texture_2d<f32>;
struct BirdOut {
    @builtin(position) position: vec4<f32>,
    @location(0) uv: vec2<f32>,
};
@vertex
fn vs_avis(@builtin(vertex_index) i: u32) -> BirdOut {
    let px = select(-1.0, 1.0, i == 1u || i == 4u || i == 5u);
    let py = select(-1.0, 1.0, i == 2u || i == 3u || i == 5u);
    let t = u.view.y;
    let a = max(u.view.x, 0.01);
    let half_height = min(0.29, a * 0.34);
    let half_width = half_height / a;
    let span = 2.0 + 2.0 * half_width;
    let x = 1.0 + half_width - fract((t * 0.24 + 0.65) / span) * span;
    let y = 0.15 + 0.11 * sin(t * 1.15) + 0.025 * sin(t * 6.283185);
    let angle = 0.0;
    let p = vec2<f32>(px * half_height, py * half_height);
    let r = vec2<f32>(cos(angle)*p.x-sin(angle)*p.y, sin(angle)*p.x+cos(angle)*p.y);
    let frame = u32(floor(fract(t / 1.000000000) * 32.0)) % 32u;
    let tile = vec2<f32>(f32(frame % 6u), f32(frame / 6u));
    let uv = vec2<f32>((px + 1.0) * 0.5, (1.0 - py) * 0.5);
    var out: BirdOut;
    out.position = vec4<f32>(x + r.x/a, y + r.y, 0.0, 1.0);
    out.uv = (tile + mix(vec2<f32>(u.view.w), vec2<f32>(1.0-u.view.w), uv)) / 6.0;
    return out;
}
@fragment
fn fs_avis(in: BirdOut) -> @location(0) vec4<f32> {
    let color = textureSample(atlas, atlas_sampler, in.uv);
    if color.a < 0.0039 { discard; }
    let raw = textureSample(normal_atlas, atlas_sampler, in.uv).rgb * 2.0 - vec3<f32>(1.0);
    let normal = raw / max(length(raw), 0.001);
    // Screen/view-space light, independent of baked color. Artistic fill.
    let key = normalize(vec3<f32>(0.55, 0.75, 0.8));
    let fill = normalize(vec3<f32>(-0.7, 0.2, 0.65));
    let light = 0.72 + 0.60 * max(dot(normal,key),0.0) + 0.22 * max(dot(normal,fill),0.0);
    var rgb = clamp(color.rgb * light, vec3<f32>(0.0), vec3<f32>(1.0));
    if u.view.z > 0.5 {
        rgb = select(1.055 * pow(rgb, vec3<f32>(1.0/2.4)) - vec3<f32>(0.055), rgb * 12.92, rgb <= vec3<f32>(0.0031308));
    }
    return vec4<f32>(rgb, color.a);
}

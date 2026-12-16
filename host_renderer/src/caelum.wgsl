// POLIGLOTA_CAELUM_01_V1
// POLIGLOTA_NUBES_02_V1
// Camera uniform: aspect, yaw radians, pitch radians, manual_srgb (0/1).
struct SkyUniform {
    camera: vec4<f32>,
    atmosphere: vec4<f32>, // seconds, clouds enabled, reserved, reserved
};
@group(0) @binding(0) var<uniform> u: SkyUniform;

struct SkyVertex {
    @builtin(position) position: vec4<f32>,
    @location(0) ndc: vec2<f32>,
};

@vertex
fn vs_sky(@builtin(vertex_index) i: u32) -> SkyVertex {
    var out: SkyVertex;
    let x = select(-1.0, 3.0, i == 1u);
    let y = select(-1.0, 3.0, i == 2u);
    out.position = vec4<f32>(x, y, 0.0, 1.0);
    out.ndc = vec2<f32>(x, y);
    return out;
}

fn hg(mu: f32, g: f32) -> f32 {
    return (1.0 - g*g) / pow(max(1.0 + g*g - 2.0*g*mu, 0.001), 1.5);
}

// Analytic planar cloud density, not a 3D participating medium.
fn cloud_hash(p: vec2<f32>) -> f32 {
    let q = fract(vec3<f32>(p.x, p.y, p.x) * 0.1031);
    let r = q + vec3<f32>(dot(q, q.yzx + vec3<f32>(33.33)));
    return fract((r.x + r.y) * r.z);
}
fn cloud_noise(p: vec2<f32>) -> f32 {
    let i = floor(p);
    let f = fract(p);
    let w = f * f * (vec2<f32>(3.0) - 2.0 * f);
    let a = mix(cloud_hash(i), cloud_hash(i + vec2<f32>(1.0, 0.0)), w.x);
    let b = mix(cloud_hash(i + vec2<f32>(0.0, 1.0)), cloud_hash(i + vec2<f32>(1.0, 1.0)), w.x);
    return mix(a, b, w.y);
}
fn cloud_fbm(p0: vec2<f32>) -> f32 {
    var p = p0;
    var result = 0.0;
    var weight = 0.5;
    let rot = mat2x2<f32>(vec2<f32>(0.8, 0.6), vec2<f32>(-0.6, 0.8));
    for (var i = 0; i < 4; i = i + 1) {
        result += weight * cloud_noise(p);
        p = rot * p * 2.03 + vec2<f32>(17.1, 9.2);
        weight *= 0.5;
    }
    return result / 0.9375;
}
fn cloud_layer(ray: vec3<f32>, sun: vec3<f32>, seconds: f32) -> vec4<f32> {
    // Ray-plane projection produces perspective compression near the horizon.
    let p = ray.xz * (0.76 / max(ray.y, 0.055)) + vec2<f32>(0.016, -0.009) * seconds;
    let n = cloud_fbm(p);
    let coverage = smoothstep(0.44, 0.64, n);
    let visibility = smoothstep(0.025, 0.16, ray.y);
    let lit_density = cloud_fbm(p + normalize(sun.xz) * 0.18);
    let edge_light = clamp((n - lit_density) * 5.5 + 0.48, 0.0, 1.0);
    let silver = pow(max(dot(ray, sun), 0.0), 9.0);
    let shade = vec3<f32>(0.24, 0.31, 0.43);
    let bright = vec3<f32>(1.12, 0.97, 0.78);
    let color = mix(shade, bright, edge_light) + vec3<f32>(0.35, 0.18, 0.06) * silver;
    return vec4<f32>(color, coverage * visibility * 0.94);
}

@fragment
fn fs_sky(in: SkyVertex) -> @location(0) vec4<f32> {
    let cam = u.camera;
    let cp = cos(cam.z);
    let sp = sin(cam.z);
    let cy = cos(cam.y);
    let sy = sin(cam.y);
    let forward = vec3<f32>(sy*cp, sp, cy*cp);
    let right = vec3<f32>(cy, 0.0, -sy);
    let up = vec3<f32>(-sy*sp, cp, -cy*sp);
    // 55-degree vertical field of view, perspective rays without 3D geometry.
    let ray = normalize(forward + 0.520567 * (right * in.ndc.x * cam.x + up * in.ndc.y));
    let sun = normalize(vec3<f32>(0.31, 0.208, 0.927)); // ~12 degrees elevation
    let altitude = max(ray.y, 0.0);
    let mu = clamp(dot(ray, sun), -1.0, 1.0);

    // Art-directed analytic approximation of Rayleigh/Mie scattering.
    let horizon = vec3<f32>(0.60, 0.59, 0.52);
    let middle = vec3<f32>(0.105, 0.28, 0.49);
    let zenith = vec3<f32>(0.018, 0.075, 0.235);
    var sky = mix(horizon, middle, smoothstep(0.0, 0.33, altitude));
    sky = mix(sky, zenith, smoothstep(0.22, 0.95, altitude));
    let rayleigh = 0.75 * (1.0 + mu*mu);
    sky *= 0.87 + 0.13 * rayleigh;
    let warm = exp(-altitude * 6.0) * (0.16 + 0.84 * pow(max(mu, 0.0), 8.0));
    sky += vec3<f32>(0.29, 0.10, 0.025) * warm;
    let haze = exp(-abs(ray.y) * 17.0);
    sky += vec3<f32>(0.075, 0.058, 0.035) * haze;
    // Continuous aerial haze below horizon; no ground or clouds in this stage.
    sky = mix(sky, vec3<f32>(0.19, 0.29, 0.39), smoothstep(0.0, 0.22, -ray.y));
    let mie = min(hg(mu, 0.84) * 0.012, 1.5);
    sky += vec3<f32>(1.0, 0.56, 0.22) * mie;
    let angle = acos(mu);
    let aa = max(fwidth(angle), 0.00035);
    let disk = 1.0 - smoothstep(0.009 - aa, 0.009 + aa, angle);
    sky += vec3<f32>(5.0, 3.5, 1.8) * disk;
    // Composite in linear light, before the existing highlight roll-off.
    if u.atmosphere.y > 0.5 && ray.y > 0.025 {
        let cloud = cloud_layer(ray, sun, u.atmosphere.x);
        sky = mix(sky, cloud.rgb, cloud.a);
    }
    // Highlight roll-off; output linear to sRGB surfaces, encode otherwise.
    sky = clamp(sky, vec3<f32>(0.0), vec3<f32>(20.0));
    sky = sky / (vec3<f32>(1.0) + sky * 0.45);
    sky = clamp(sky, vec3<f32>(0.0), vec3<f32>(1.0));
    if cam.w > 0.5 {
        sky = select(1.055 * pow(sky, vec3<f32>(1.0/2.4)) - vec3<f32>(0.055), sky*12.92, sky <= vec3<f32>(0.0031308));
    }
    return vec4<f32>(sky, 1.0);
}

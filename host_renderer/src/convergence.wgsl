struct Out {
    @builtin(position) position: vec4<f32>,
    @location(0) color: vec3<f32>,
};
@vertex fn vs_main(@location(0) pos: vec2<f32>, @location(1) color: vec3<f32>) -> Out {
    var o: Out;
    o.position = vec4<f32>(pos, 0.0, 1.0);
    o.color = color;
    return o;
}
@fragment fn fs_main(o: Out) -> @location(0) vec4<f32> {
    return vec4<f32>(o.color, 1.0);
}

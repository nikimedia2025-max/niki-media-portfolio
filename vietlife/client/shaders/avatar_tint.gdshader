shader_type canvas_item;
// Maps the grey levels of a tinted avatar layer onto a dye / skin colour.
// v <= base_level : tint * v / base_level  (outline and cel shade become darker versions of the tint)
// v >  base_level : tint lerped toward white (sheen), so dark hair still shows a highlight.

uniform vec4 tint : source_color = vec4(1.0);
uniform float base_level = 0.9098;
uniform float sheen = 0.55;

void fragment() {
	vec4 tex = texture(TEXTURE, UV);
	float v = tex.r;
	vec3 lo = tint.rgb * (v / base_level);
	vec3 hi = mix(tint.rgb, vec3(1.0), clamp((v - base_level) / (1.0 - base_level), 0.0, 1.0) * sheen);
	// COLOR arrives as texture * (inherited) modulate; keep the modulate so fades still work.
	vec4 modulate = tex.a > 0.0001 ? COLOR / tex : vec4(1.0);
	COLOR = vec4(v <= base_level ? lo : hi, tex.a * tint.a) * modulate;
}

#version 330 core
in vec2 TexCoords;
out vec4 color;

uniform sampler2D text;
uniform vec3 textColor;
uniform float textAlpha;
uniform float textImage;   // 1: `text` is a premultiplied RGBA image (fruit icons), not a coverage mask

void main()
{
    vec4 s = texture(text, TexCoords);
    if (textImage > 0.5) {
        color = vec4(s.rgb / max(s.a, 1e-4), s.a * textAlpha);
        return;
    }
    color = vec4(textColor, textAlpha) * vec4(1.0, 1.0, 1.0, s.r);
}

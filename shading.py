# Модели освещения. Источники (L, E) приходят из lights.getLight.
# 0 Phong, 1 Toon, 2 Cook-Torrance, 3 Oren-Nayar, 4 Minnaert
from OpenGL.GL import glUniform3f, glUniform1i, glUniform1f, glGetUniformLocation

SHADING_GLSL = """
uniform vec3  cameraPos;
uniform int   lightingModel;
uniform float shininess;
uniform float roughness;
uniform float specStrength;

const float PI = 3.14159265;

vec3 shadePhong(vec3 N, vec3 L, vec3 V, vec3 base, vec3 E) {
    float ndotl = max(dot(N, L), 0.0);
    vec3  R     = reflect(-L, N);
    float spec  = 0.0;
    if (ndotl > 0.0)
        spec = pow(max(dot(R, V), 0.0), shininess);
    return E * (base * ndotl + specStrength * spec);
}

vec3 shadeToon(vec3 N, vec3 L, vec3 V, vec3 base, vec3 E) {
    float diff = max(dot(N, L), 0.0);
    float band;
    if      (diff > 0.70) band = 1.00;
    else if (diff > 0.35) band = 0.55;
    else if (diff > 0.12) band = 0.28;
    else                  band = 0.08;

    vec3  R    = reflect(-L, N);
    float spec = 0.0;
    if (diff > 0.0)
        spec = step(0.55, pow(max(dot(R, V), 0.0), shininess));

    float rim = step(0.50, 1.0 - max(dot(N, V), 0.0)) * step(0.05, diff);
    return E * (base * band + specStrength * spec + base * rim * 0.30);
}

vec3 shadeCookTorrance(vec3 N, vec3 L, vec3 V, vec3 base, vec3 E) {
    float NdotL = max(dot(N, L), 0.0);
    if (NdotL <= 0.0)
        return vec3(0.0);

    vec3  H     = normalize(L + V);
    float NdotV = max(dot(N, V), 0.0001);
    float NdotH = max(dot(N, H), 0.0001);
    float VdotH = max(dot(V, H), 0.0001);

    float m  = max(roughness, 0.05);
    float m2 = m * m;
    float c2 = NdotH * NdotH;
    float t2 = (1.0 - c2) / c2;
    float D  = exp(-t2 / m2) / (PI * m2 * c2 * c2);

    float G = min(1.0, min(
        2.0 * NdotH * NdotV / VdotH,
        2.0 * NdotH * NdotL / VdotH));

    vec3  F0 = mix(vec3(0.04), base, 0.2);
    vec3  F  = F0 + (1.0 - F0) * pow(1.0 - VdotH, 5.0);

    vec3 spec = specStrength * F * D * G / (PI * NdotV * NdotL);
    spec = min(spec, vec3(6.0));
    vec3 kD = (1.0 - F) * base;
    return E * (kD * NdotL + spec * NdotL);
}

vec3 shadeOrenNayar(vec3 N, vec3 L, vec3 V, vec3 base, vec3 E) {
    float NdotL = max(dot(N, L), 0.0);
    float NdotV = max(dot(N, V), 0.0);
    float s     = dot(L, V) - NdotL * NdotV;
    float t     = mix(1.0, max(NdotL, NdotV), step(0.0, s));
    float s2    = roughness * roughness;
    float A     = 1.0 - 0.5 * s2 / (s2 + 0.33);
    float B     = 0.45 * s2 / (s2 + 0.09);
    return E * base * NdotL * (A + B * s / max(t, 0.001));
}

vec3 shadeMinnaert(vec3 N, vec3 L, vec3 V, vec3 base, vec3 E) {
    float k     = clamp(roughness, 0.2, 1.2);
    float NdotL = max(dot(N, L), 0.0);
    float NdotV = max(dot(N, V), 0.001);
    return E * base * pow(NdotL, k) * pow(NdotV, k);
}

vec3 applyLighting(vec3 N, vec3 P, vec3 base) {
    vec3 V      = normalize(cameraPos - P);
    vec3 result = 0.10 * base;
    for (int i = 0; i < LIGHT_COUNT; i++) {
        vec3 L, E;
        getLight(i, P, L, E);
        if      (lightingModel == 0) result += shadePhong(N, L, V, base, E);
        else if (lightingModel == 1) result += shadeToon(N, L, V, base, E);
        else if (lightingModel == 2) result += shadeCookTorrance(N, L, V, base, E);
        else if (lightingModel == 3) result += shadeOrenNayar(N, L, V, base, E);
        else                         result += shadeMinnaert(N, L, V, base, E);
    }
    return result;
}
"""

# стол, тарелка, кружка, книга, ваза — у каждого своя модель из лекции
MATERIALS = [
    {"name": "Oren-Nayar",    "model": 3, "shininess": 8.0,  "roughness": 0.70, "ks": 0.05},  # стол
    {"name": "Phong",         "model": 0, "shininess": 64.0, "roughness": 0.20, "ks": 0.55},  # тарелка
    {"name": "Toon",          "model": 1, "shininess": 40.0, "roughness": 0.40, "ks": 0.80},  # кружка
    {"name": "Minnaert",      "model": 4, "shininess": 16.0, "roughness": 0.55, "ks": 0.10},  # книга
    {"name": "Cook-Torrance", "model": 2, "shininess": 32.0, "roughness": 0.22, "ks": 0.90},  # ваза
]


def send(prog, material, camera_pos):
    glUniform3f(glGetUniformLocation(prog, "cameraPos"), *camera_pos)
    glUniform1i(glGetUniformLocation(prog, "lightingModel"), material["model"])
    glUniform1f(glGetUniformLocation(prog, "shininess"), material["shininess"])
    glUniform1f(glGetUniformLocation(prog, "roughness"), material["roughness"])
    glUniform1f(glGetUniformLocation(prog, "specStrength"), material["ks"])

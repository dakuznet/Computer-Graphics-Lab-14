import math
import glfw
from OpenGL.GL import *

LIGHTS_GLSL = """
#define LIGHT_COUNT 3
struct Light {
    int   type;      
    vec3  color;
    float intensity;
    vec3  pos;
    vec3  dir;
    float cosCone;   
};
uniform Light lights[LIGHT_COUNT];

void getLight(int i, vec3 P, out vec3 L, out vec3 E) {
    E = lights[i].color * lights[i].intensity;

    if (lights[i].type == 1) {              
        L = -lights[i].dir;
        return;
    }

    float d = length(lights[i].pos - P);     
    L = (lights[i].pos - P) / d;
    E /= 1.0 + 0.09 * d + 0.032 * d * d;    

    if (lights[i].type == 2 && dot(-L, lights[i].dir) < lights[i].cosCone)
        E = vec3(0.0);                      
}
"""

sources = [
    {"name": "Точечный", "color": (1.0, 0.8, 0.55), "intensity": 1.6,
     "pos": [-0.5, 2.2, 0.3], "yaw": 0, "pitch": 0, "cone": 0},
    {"name": "Направленный", "color": (0.65, 0.75, 1.0), "intensity": 0.45,
     "pos": [0, 0, 0], "yaw": -145, "pitch": -50, "cone": 0},
    {"name": "Прожектор", "color": (1.0, 1.0, 0.92), "intensity": 2.0,
     "pos": [3.0, 3.2, 1.8], "yaw": -157, "pitch": -38, "cone": 17},
]
current = 0      
last_time = 0.0

def direction(s):
    y, p = math.radians(s["yaw"]), math.radians(s["pitch"])
    return (math.cos(p) * math.sin(y), math.sin(p), math.cos(p) * math.cos(y))

def update(win):
    global current, last_time
    dt = min(glfw.get_time() - last_time, 0.1)   
    last_time = glfw.get_time()

    def down(key):
        return glfw.get_key(win, key) == glfw.PRESS

    def axis(minus, plus):                       
        return down(plus) - down(minus)

    if down(glfw.KEY_1): current = 0
    if down(glfw.KEY_2): current = 1
    if down(glfw.KEY_3): current = 2
    s = sources[current]

    s["intensity"] += 1.5 * dt * axis(glfw.KEY_MINUS, glfw.KEY_EQUAL)
    s["intensity"] = max(s["intensity"], 0.0)
    title = f"{s['name']} | интенсивность {s['intensity']:.2f}"

    if current != 1:      
        s["pos"][0] += 2.5 * dt * axis(glfw.KEY_LEFT, glfw.KEY_RIGHT)
        s["pos"][1] += 2.5 * dt * axis(glfw.KEY_PAGE_DOWN, glfw.KEY_PAGE_UP)
        s["pos"][2] += 2.5 * dt * axis(glfw.KEY_UP, glfw.KEY_DOWN)
        title += " | положение {:.1f} {:.1f} {:.1f}".format(*s["pos"])

    if current != 0:      
        s["yaw"] += 45 * dt * axis(glfw.KEY_D, glfw.KEY_A)
        s["pitch"] += 45 * dt * axis(glfw.KEY_S, glfw.KEY_W)
        title += " | направление {:.2f} {:.2f} {:.2f}".format(*direction(s))

    if current == 2:      
        s["cone"] += 20 * dt * axis(glfw.KEY_LEFT_BRACKET, glfw.KEY_RIGHT_BRACKET)
        s["cone"] = min(max(s["cone"], 3), 80)
        title += f" | конус {2 * s['cone']:.0f}°"

    glfw.set_window_title(win, title)

def send(prog):
    for i, s in enumerate(sources):
        def loc(field):
            return glGetUniformLocation(prog, f"lights[{i}].{field}")
        glUniform1i(loc("type"), i)
        glUniform3f(loc("color"), *s["color"])
        glUniform1f(loc("intensity"), s["intensity"])
        glUniform3f(loc("pos"), *s["pos"])
        glUniform3f(loc("dir"), *direction(s))
        glUniform1f(loc("cosCone"), math.cos(math.radians(s["cone"])))
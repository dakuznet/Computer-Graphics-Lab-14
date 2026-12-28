import math
import ctypes
import os
import numpy as np
import glfw
from OpenGL.GL import *
import lights
import shading

# шейдеры
vert_src = """
#version 330 core
layout(location=0) in vec3 pos;
layout(location=1) in vec2 uv;
layout(location=2) in vec3 normal;
uniform mat4 model;
uniform mat4 vp;
out vec3 vNormal;
out vec2 vUV;
out vec3 vWorld;
void main() {
    vec4 w = model * vec4(pos, 1.0);
    vWorld = w.xyz;
    vNormal = normalize(mat3(model) * normal);
    vUV = uv;
    gl_Position = vp * w;
}
"""

frag_src = """#version 330 core
in vec3 vNormal;
in vec2 vUV;
in vec3 vWorld;
uniform sampler2D tex;
out vec4 color;
""" + lights.LIGHTS_GLSL + shading.SHADING_GLSL + """
void main() {
    vec3 N = normalize(vNormal);
    vec3 base = texture(tex, vUV).rgb;
    color = vec4(applyLighting(N, vWorld, base), 1.0);
}
"""

# сборка шейдеров
def make_program(v_src, f_src):
    vs = glCreateShader(GL_VERTEX_SHADER)
    glShaderSource(vs, v_src)
    glCompileShader(vs)
    log = glGetShaderInfoLog(vs)
    if not glGetShaderiv(vs, GL_COMPILE_STATUS):
        raise RuntimeError(log.decode() if isinstance(log, bytes) else log)

    fs = glCreateShader(GL_FRAGMENT_SHADER)
    glShaderSource(fs, f_src)
    glCompileShader(fs)
    log = glGetShaderInfoLog(fs)
    if not glGetShaderiv(fs, GL_COMPILE_STATUS):
        raise RuntimeError(log.decode() if isinstance(log, bytes) else log)

    prog = glCreateProgram()
    glAttachShader(prog, vs)
    glAttachShader(prog, fs)
    glLinkProgram(prog)
    log = glGetProgramInfoLog(prog)
    if not glGetProgramiv(prog, GL_LINK_STATUS):
        raise RuntimeError(log.decode() if isinstance(log, bytes) else log)
    return prog

# матрицы
def rot_x(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1,0,0,0],[0,c,-s,0],[0,s,c,0],[0,0,0,1]], np.float32)

def rot_y(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c,0,s,0],[0,1,0,0],[-s,0,c,0],[0,0,0,1]], np.float32)

def move(x, y, z):
    m = np.eye(4, dtype=np.float32)
    m[0,3], m[1,3], m[2,3] = x, y, z
    return m

def scale(s):
    m = np.eye(4, dtype=np.float32)
    m[0,0] = m[1,1] = m[2,2] = s
    return m

def perspective(fov, aspect):
    f = 1.0 / math.tan(math.radians(fov) / 2)
    near, far = 0.1, 200.0
    m = np.zeros((4,4), np.float32)
    m[0,0] = f / aspect
    m[1,1] = f
    m[2,2] = (far + near) / (near - far)
    m[2,3] = 2 * far * near / (near - far)
    m[3,2] = -1
    return m

def set_matrix(prog, name, m):
    glUniformMatrix4fv(glGetUniformLocation(prog, name), 1, GL_TRUE, m)

# загрузка obj: вершины + текстурные координаты + нормали
def load_obj(path):
    verts, uvs, norms, data = [], [], [], []
    tris = 0
    f = open(path, "r")
    for line in f:
        p = line.split()
        if len(p) == 0:
            continue

        if p[0] == "v":
            verts.append((float(p[1]), float(p[2]), float(p[3])))
        elif p[0] == "vt":
            uvs.append((float(p[1]), float(p[2])))
        elif p[0] == "vn":
            norms.append((float(p[1]), float(p[2]), float(p[3])))
        elif p[0] == "f":
            idx = []
            for token in p[1:]:
                s = token.split("/")          # формат v/vt/vn
                vi = int(s[0]) - 1            # в obj нумерация с 1
                ti = int(s[1]) - 1 if len(s) > 1 and s[1] else vi
                ni = int(s[2]) - 1 if len(s) > 2 and s[2] else -1
                idx.append((vi, ti, ni))
            for k in range(1, len(idx) - 1):  # грань -> веер треугольников
                for vi, ti, ni in (idx[0], idx[k], idx[k+1]):
                    nn = norms[ni] if ni >= 0 else (0.0, 1.0, 0.0)
                    data += [*verts[vi], *uvs[ti], *nn]
                tris += 1
    f.close()
    return data, tris

# VBO+VAO: pos3 + uv2 + normal3 = 8 float на вершину
def make_buffer(data):
    arr = np.array(data, np.float32)
    vao = glGenVertexArrays(1)
    vbo = glGenBuffers(1)
    glBindVertexArray(vao)
    glBindBuffer(GL_ARRAY_BUFFER, vbo)
    glBufferData(GL_ARRAY_BUFFER, arr.nbytes, arr, GL_STATIC_DRAW)
    glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 32, ctypes.c_void_p(0))
    glEnableVertexAttribArray(0)
    glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, 32, ctypes.c_void_p(12))
    glEnableVertexAttribArray(1)
    glVertexAttribPointer(2, 3, GL_FLOAT, GL_FALSE, 32, ctypes.c_void_p(20))
    glEnableVertexAttribArray(2)
    glBindVertexArray(0)
    return vao, len(data) // 8

# текстуры
def upload(img):
    S = img.shape[0]
    tex = glGenTextures(1)
    glBindTexture(GL_TEXTURE_2D, tex)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_REPEAT)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_REPEAT)
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB, S, S, 0, GL_RGB, GL_UNSIGNED_BYTE, img)
    return tex

def tex_wood():
    S = 256
    img = np.zeros((S,S,3), np.uint8)
    for i in range(S):
        for j in range(S):
            k = 0.5 + 0.5*math.sin(j*0.16 + math.sin(i*0.03)*2.0)
            img[i,j] = (int(120+65*k), int(78+45*k), int(42+28*k))
    return upload(img)

def tex_porcelain():
    S = 128
    img = np.zeros((S,S,3), np.uint8)
    for i in range(S):
        v = i/S
        for j in range(S):
            img[i,j] = (60,95,175) if 0.76 < v < 0.85 else (242,242,236)
    return upload(img)

def tex_mug():
    S = 128
    img = np.zeros((S,S,3), np.uint8)
    for i in range(S):
        for j in range(S):
            img[i,j] = (45,80,165) if (i//12) % 2 == 0 else (245,245,240)
    return upload(img)

def tex_book():
    S = 128
    img = np.zeros((S,S,3), np.uint8)
    for i in range(S):
        v = i/S
        for j in range(S):
            u = j/S
            if 0.15 < v < 0.20 or 0.80 < v < 0.85:
                img[i,j] = (205,170,70)
            elif 0.42 < v < 0.58 and 0.2 < u < 0.8:
                img[i,j] = (215,185,95)
            else:
                img[i,j] = (115, 35, 40)
    return upload(img)

def tex_vase():
    S = 128
    img = np.zeros((S,S,3), np.uint8)
    for i in range(S):
        for j in range(S):
            k = 0.5 + 0.5*math.sin(j*0.2 + i*0.05)
            img[i,j] = (int(40+40*k), int(140+50*k), int(150+50*k))
    return upload(img)

# композиция
scene_files = ["table.obj", "plate.obj", "mug.obj", "book.obj", "vase.obj"]
placements = [
    ((0.0,  0.00,  0.0), 1.0,   0),   # стол
    ((-1.0, 0.00,  1.2), 1.0,   0),   # тарелка
    (( 1.5, 0.00,  1.5), 1.0, -35),   # кружка
    ((-2.3, 0.00, -1.2), 1.0,  18),   # книга
    (( 1.1, 0.00, -1.6), 1.0,   0),   # ваза
]

# камера фиксированная
YAW, PITCH, DIST = -25.0, 18.0, 12.0
CENTER = (0.0, 0.5, 0.0)

def main():
    for name in scene_files:
        if not os.path.exists(name):
            print("Нет моделей")
            return

    glfw.init()
    glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 3)
    glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 3)
    glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE)
    win = glfw.create_window(1000, 640, "Lab 14 - Scene", None, None)
    glfw.make_context_current(win)
    glEnable(GL_DEPTH_TEST)
    glClearColor(0.10, 0.11, 0.14, 1.0)

    prog = make_program(vert_src, frag_src)
    textures = [tex_wood(), tex_porcelain(),
                tex_mug(), tex_book(), tex_vase()]

    objects = []
    for name in scene_files:
        data, _ = load_obj(name)
        vao, cnt = make_buffer(data)
        objects.append((vao, cnt))

    view = (move(0, 0, -DIST) @ rot_x(math.radians(PITCH))
            @ rot_y(math.radians(YAW)) @ move(-CENTER[0], -CENTER[1], -CENTER[2]))

    cam = np.linalg.inv(view)[:3, 3]
    camera_pos = (float(cam[0]), float(cam[1]), float(cam[2]))

    print("Модели освещения:")
    for name, mat in zip(scene_files, shading.MATERIALS):
        print(f"  {name}: {mat['name']}")

    glfw.set_window_title(win, f"Lab 14: {len(objects)} объектов")

    while not glfw.window_should_close(win):
        glfw.poll_events()
        lights.update(win)
        w, h = glfw.get_framebuffer_size(win)
        glViewport(0, 0, w, h)
        vp = perspective(50, w / max(h, 1)) @ view
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)

        glUseProgram(prog)
        set_matrix(prog, "vp", vp)
        lights.send(prog)
        glUniform1i(glGetUniformLocation(prog, "tex"), 0)
        glActiveTexture(GL_TEXTURE0)

        for i in range(len(objects)):
            vao, cnt = objects[i]
            pos, s, ang = placements[i]
            model = move(*pos) @ rot_y(math.radians(ang)) @ scale(s)
            set_matrix(prog, "model", model)
            shading.send(prog, shading.MATERIALS[i], camera_pos)
            glBindTexture(GL_TEXTURE_2D, textures[i])
            glBindVertexArray(vao)
            glDrawArrays(GL_TRIANGLES, 0, cnt)

        glfw.swap_buffers(win)

    glfw.terminate()

if __name__ == "__main__":
    main()
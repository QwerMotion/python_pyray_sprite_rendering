import pyray as rl
import math
import os

# --- KONFIGURATION ---
MODEL_PATH = "player_1.gltf"
OUTPUT_FILENAME = "spritesheet_shaded.png"
OUTPUT_DIR = "output_shaded_v2" # Neuer Ordner für diesen Test

FRAME_WIDTH = 128
FRAME_HEIGHT = 128
FPS = 24                  # Animation FPS
TARGET_FPS = 6            # Gewünschte Output FPS

USE_ORTHOGRAPHIC = True
CAMERA_ZOOM = 3.0
CAMERA_PITCH = 30.0

# Richtungen (Isometric 8-Way)
DIRECTIONS = [0, 45, 90, 135, 180, 225, 270, 315]

# --- SHADER DEFINITION (ASCII ONLY!) ---
# Wir nutzen Byte-Strings (b"..."). Hier dürfen KEINE Umlaute stehen!

SHADER_VS = b"""
#version 330
in vec3 vertexPosition;
in vec2 vertexTexCoord;
in vec3 vertexNormal;
in vec4 vertexColor;

out vec2 fragTexCoord;
out vec4 fragColor;
out vec3 fragNormal;

uniform mat4 mvp;
uniform mat4 matNormal;

void main() {
    fragTexCoord = vertexTexCoord;
    fragColor = vertexColor;
    // Rotate normal based on model rotation
    fragNormal = normalize(vec3(matNormal * vec4(vertexNormal, 1.0)));
    gl_Position = mvp * vec4(vertexPosition, 1.0);
}
"""

SHADER_FS = b"""
#version 330
in vec2 fragTexCoord;
in vec4 fragColor;
in vec3 fragNormal;

out vec4 finalColor;

uniform sampler2D texture0;
uniform vec4 colDiffuse;

// Light Configuration
const vec3 lightDir = normalize(vec3(1.5, 2.0, 1.0)); 
const vec4 lightColor = vec4(1.0, 1.0, 1.0, 1.0);
const vec4 ambientColor = vec4(0.4, 0.4, 0.4, 1.0);

void main() {
    vec4 texelColor = texture(texture0, fragTexCoord);
    
    // Calculate shading (N dot L)
    float NdotL = max(dot(fragNormal, lightDir), 0.0);
    
    // Combine diffuse and ambient
    vec4 diffuse = texelColor * colDiffuse * lightColor * NdotL;
    vec4 ambient = texelColor * colDiffuse * ambientColor;
    
    finalColor = diffuse + ambient;
    
    // Preserve Alpha
    finalColor.a = texelColor.a * colDiffuse.a;
}
"""

def main():
    # Fenster initialisieren (versteckt)
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(FRAME_WIDTH, FRAME_HEIGHT, "Renderer")
    
    # Check ob Datei existiert
    if not os.path.exists(MODEL_PATH):
        print(f"FEHLER: Modelldatei '{MODEL_PATH}' nicht gefunden!")
        return

    # Modell laden
    model = rl.load_model(MODEL_PATH.encode('utf-8'))
    
    # --- SHADER LADEN UND ZUWEISEN ---
    shader = rl.load_shader_from_memory(SHADER_VS, SHADER_FS)
    # Shader auf alle Materialien des Modells anwenden
    for i in range(model.materialCount):
        model.materials[i].shader = shader
    
    # Animationen laden
    anim_count = rl.ffi.new("int *", 0)
    anims = rl.load_model_animations(MODEL_PATH.encode('utf-8'), anim_count)
    real_anim_count = anim_count[0]
    
    print(f"Modell geladen. Shader zugewiesen. Gefundene Animationen: {real_anim_count}")
    
    # Kamera Setup
    camera = rl.Camera3D()
    camera.position = rl.Vector3(10.0, 10.0, 10.0) 
    camera.target = rl.Vector3(0.0, 1.0, 0.0)
    camera.up = rl.Vector3(0.0, 1.0, 0.0)
    
    if USE_ORTHOGRAPHIC:
        camera.projection = rl.CAMERA_ORTHOGRAPHIC
        camera.fovy = CAMERA_ZOOM 
    else:
        camera.projection = rl.CAMERA_PERSPECTIVE
        camera.fovy = 45.0

    target = rl.load_render_texture(FRAME_WIDTH, FRAME_HEIGHT)
    
    # Berechne Frame-Skip basierend auf FPS
    frame_skip = max(1, int(FPS / TARGET_FPS))
    print(f"Frame-Skip: {frame_skip} (jeder {frame_skip}. Frame wird gerendert)")

    # Hauptausgabeordner
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Speichere Frames: [animation_index][direction_index][frame_index]
    all_animations = []

    # --- RENDERING LOOP ---
    
    if real_anim_count > 0:
        for i in range(real_anim_count):
            anim = anims[i]
            total_frames = anim.frameCount
            rendered_frames_count = len(range(0, total_frames, frame_skip))
            
            # Name holen
            try:
                anim_name = rl.ffi.string(anim.name).decode('utf-8') if anim.name else f"animation_{i}"
            except:
                anim_name = f"animation_{i}"
            
            print(f"Rendere Animation {i+1}/{real_anim_count} ({anim_name}): {rendered_frames_count} Frames")
            
            # Ordner für Animation
            anim_dir = os.path.join(OUTPUT_DIR, anim_name)
            os.makedirs(anim_dir, exist_ok=True)

            directions_frames = []
            
            # Durch alle 8 Richtungen loopen
            for dir_idx, angle in enumerate(DIRECTIONS):
                
                direction_name = f"rotation_{angle}"
                direction_dir = os.path.join(anim_dir, direction_name)
                os.makedirs(direction_dir, exist_ok=True)

                # Modell rotieren (Y-Achse)
                model.transform = rl.matrix_rotate_y(math.radians(angle))
                
                direction_frames = []
                
                # Durch die Frames der Animation loopen (mit Skip)
                for frame in range(0, anim.frameCount, frame_skip):
                    
                    # Animation auf das Model anwenden
                    rl.update_model_animation(model, anim, frame)
                    
                    # --- RENDER PASS ---
                    rl.begin_texture_mode(target)
                    rl.clear_background(rl.BLANK)
                    
                    rl.begin_mode_3d(camera)
                    rl.draw_model(model, rl.Vector3(0,0,0), 1.0, rl.WHITE)
                    rl.end_mode_3d()
                    rl.end_texture_mode()
                    
                    # Bild speichern
                    image = rl.load_image_from_texture(target.texture)
                    rl.image_flip_vertical(image)
                    direction_frames.append(image)
                
                # Strip speichern (für Debugging und Übersicht)
                if len(direction_frames) > 0:
                    strip_width = len(direction_frames) * FRAME_WIDTH
                    strip_img = rl.gen_image_color(strip_width, FRAME_HEIGHT, rl.BLANK)
                    for f_idx, f_img in enumerate(direction_frames):
                        rl.image_draw(strip_img, f_img, 
                                    rl.Rectangle(0,0,FRAME_WIDTH, FRAME_HEIGHT),
                                    rl.Rectangle(f_idx*FRAME_WIDTH, 0, FRAME_WIDTH, FRAME_HEIGHT),
                                    rl.WHITE)
                    
                    strip_path = os.path.join(direction_dir, f"{direction_name}.png")
                    rl.export_image(strip_img, strip_path.encode('utf-8'))
                    rl.unload_image(strip_img)
                    print(f"  -> Richtung {angle}° fertig: {strip_path}")

                directions_frames.append(direction_frames)
            
            all_animations.append(directions_frames)
    else:
        print("Keine Animationen gefunden! Rendere statisches Bild.")
        anim_dir = os.path.join(OUTPUT_DIR, "static")
        os.makedirs(anim_dir, exist_ok=True)
        
        static_directions = []
        for angle in DIRECTIONS:
             direction_name = f"rotation_{angle}"
             direction_dir = os.path.join(anim_dir, direction_name)
             os.makedirs(direction_dir, exist_ok=True)

             model.transform = rl.matrix_rotate_y(math.radians(angle))
             rl.begin_texture_mode(target)
             rl.clear_background(rl.BLANK)
             rl.begin_mode_3d(camera)
             rl.draw_model(model, rl.Vector3(0,0,0), 1.0, rl.WHITE)
             rl.end_mode_3d()
             rl.end_texture_mode()
             image = rl.load_image_from_texture(target.texture)
             rl.image_flip_vertical(image)
             
             # Einzelbild speichern
             path = os.path.join(direction_dir, f"{direction_name}.png")
             rl.export_image(image, path.encode('utf-8'))
             print(f"  -> Statisch {angle}° gespeichert.")
             
             static_directions.append([image])
        all_animations.append(static_directions)

    # --- SPRITESHEET ZUSAMMENBAUEN ---
    if len(all_animations) > 0:
        # Reorganisiere: Jede Zeile = 1 Animation + 1 Richtung
        rows_data = []
        
        for anim_idx, directions_frames in enumerate(all_animations):
            for dir_idx, frames in enumerate(directions_frames):
                rows_data.append({
                    'animation': anim_idx,
                    'direction': dir_idx,
                    'frames': frames
                })
        
        if len(rows_data) > 0:
            rows = len(rows_data)
            cols = max(len(row['frames']) for row in rows_data)
            
            print(f"\nErstelle Gesamt-Spritesheet: {cols} Spalten x {rows} Zeilen")
            
            sheet_width = cols * FRAME_WIDTH
            sheet_height = rows * FRAME_HEIGHT
            
            spritesheet = rl.gen_image_color(sheet_width, sheet_height, rl.BLANK)
            
            for row_idx, row_data in enumerate(rows_data):
                for col_idx, img in enumerate(row_data['frames']):
                    dst_rect = rl.Rectangle(col_idx * FRAME_WIDTH, row_idx * FRAME_HEIGHT, FRAME_WIDTH, FRAME_HEIGHT)
                    src_rect = rl.Rectangle(0, 0, FRAME_WIDTH, FRAME_HEIGHT)
                    
                    rl.image_draw(spritesheet, img, src_rect, dst_rect, rl.WHITE)
                    rl.unload_image(img) # Image aus Speicher entfernen

            full_path = os.path.join(OUTPUT_DIR, OUTPUT_FILENAME)
            rl.export_image(spritesheet, full_path.encode('utf-8'))
            print(f"FERTIG! Großes Spritesheet gespeichert unter:\n{full_path}")
    else:
        print("Fehler: Keine Frames generiert.")

    # Cleanup
    if real_anim_count > 0:
        rl.unload_model_animations(anims, real_anim_count)
    
    rl.unload_shader(shader) # Wichtig: Shader entladen
    rl.unload_render_texture(target)
    rl.unload_model(model)
    rl.close_window()

if __name__ == "__main__":
    main()

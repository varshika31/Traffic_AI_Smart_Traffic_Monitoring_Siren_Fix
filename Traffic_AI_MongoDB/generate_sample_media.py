import cv2
import os
import numpy as np

def generate_rain_storm_sample(source_path, target_path, num_frames=300):
    """
    Synthesize a rainy / foggy hazardous traffic video clip by applying
    atmospheric scattering, rain streaks, and reduced contrast on traffic video frames.
    """
    if not os.path.exists(source_path):
        print(f"Source video {source_path} not found.")
        return

    cap = cv2.VideoCapture(source_path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 15.0
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(target_path, fourcc, fps, (w, h))

    np.random.seed(42)
    # Generate rain streak positions
    num_drops = 400
    drop_x = np.random.randint(0, w, num_drops)
    drop_y = np.random.randint(0, h, num_drops)
    drop_len = np.random.randint(12, 28, num_drops)
    drop_speed = np.random.randint(15, 25, num_drops)

    frame_idx = 0
    while frame_idx < num_frames:
        ret, frame = cap.read()
        if not ret:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ret, frame = cap.read()
            if not ret:
                break

        # 1. Darken and desaturate frame (overcast / rain storm lighting)
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV).astype(np.float32)
        hsv[:, :, 1] *= 0.75  # desaturate
        hsv[:, :, 2] *= 0.65  # darken
        storm_frame = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)

        # 2. Add atmospheric fog haze overlay
        fog_layer = np.full((h, w, 3), 185, dtype=np.uint8)
        storm_frame = cv2.addWeighted(storm_frame, 0.72, fog_layer, 0.28, 0)

        # 3. Draw falling rain streaks
        drop_y = (drop_y + drop_speed) % h
        drop_x = (drop_x + 3) % w  # slight slant from wind
        for i in range(num_drops):
            cv2.line(
                storm_frame,
                (int(drop_x[i]), int(drop_y[i])),
                (int(drop_x[i] + 4), int(drop_y[i] + drop_len[i])),
                (220, 230, 240),
                1
            )

        out.write(storm_frame)
        frame_idx += 1

    cap.release()
    out.release()
    print(f"Generated hazardous rainy traffic video: {target_path} ({frame_idx} frames)")

if __name__ == '__main__':
    src = os.path.join('static', 'samples', 'traffic_sample_highway.mp4')
    tgt = os.path.join('static', 'samples', 'traffic_sample_rain_storm.mp4')
    generate_rain_storm_sample(src, tgt, num_frames=350)

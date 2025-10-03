import cv2
import mediapipe as mp
import time
import serial
import serial.tools.list_ports

# ==========================
# Arduino auto-detect
# ==========================
def find_arduino():
    ports = serial.tools.list_ports.comports()
    for port in ports:
        if "Arduino" in port.description or "CH340" in port.description:
            return port.device
    return None

arduino_port = find_arduino()
if arduino_port is None:
    print("⚠️ No Arduino detected! LCD output will be skipped.")
    arduino = None
else:
    try:
        arduino = serial.Serial(arduino_port, 9600, timeout=1)
        time.sleep(2)
        print(f"✅ Connected to Arduino on {arduino_port}")
    except Exception as e:
        print(f"⚠️ Could not open {arduino_port}: {e}")
        arduino = None

# ==========================
# Mediapipe setup
# ==========================
mp_face = mp.solutions.face_mesh
mp_hands = mp.solutions.hands
mp_draw = mp.solutions.drawing_utils
mp_drawing_styles = mp.solutions.drawing_styles

face = mp_face.FaceMesh(min_detection_confidence=0.5, min_tracking_confidence=0.5)
hands = mp_hands.Hands(max_num_hands=1, min_detection_confidence=0.7)

# ==========================
# Helper functions
# ==========================
def count_fingers(hand_landmarks):
    finger_tips = [8, 12, 16, 20]   # index, middle, ring, pinky
    finger_pips = [6, 10, 14, 18]
    count = 0
    for tip, pip in zip(finger_tips, finger_pips):
        if hand_landmarks.landmark[tip].y < hand_landmarks.landmark[pip].y:
            count += 1
    return count

def detect_expression(landmarks):
    mouth_left = landmarks.landmark[61].x
    mouth_right = landmarks.landmark[291].x
    mouth_gap = mouth_right - mouth_left

    brow_left = landmarks.landmark[70].y
    brow_right = landmarks.landmark[300].y
    eye_left = landmarks.landmark[159].y
    eye_right = landmarks.landmark[386].y

    brow_gap = ((brow_left + brow_right) / 2) - ((eye_left + eye_right) / 2)

    if mouth_gap > 0.08:
        return "smile"
    elif brow_gap < -0.03:
        return "angry"
    else:
        return "neutral"

# ==========================
# Stages definition
# ==========================
stages = [
    {"type": "fingers", "value": 2, "message": "Show number 2"},
    {"type": "face", "value": "angry", "message": "Show angry face"},
    {"type": "combo", "value": (3, "smile"), "message": "Show number 3 with smile face"}
]

TIME_LIMIT = 30
stage_cleared = [False, False, False]

cap = cv2.VideoCapture(1)

for i, stage in enumerate(stages):
    start_time = time.time()
    cleared = False
    gesture_detected_time = None  # Track first correct gesture detection

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results_face = face.process(frame_rgb)
        results_hands = hands.process(frame_rgb)

        expression = None
        fingers = None

        # Draw simplified face landmarks (contours only)
        if results_face.multi_face_landmarks:
            for lm in results_face.multi_face_landmarks:
                expression = detect_expression(lm)
                mp_draw.draw_landmarks(
                    frame, lm, mp_face.FACEMESH_CONTOURS,
                    landmark_drawing_spec=None,
                    connection_drawing_spec=mp_drawing_styles.get_default_face_mesh_contours_style()
                )

        # Draw hand landmarks
        if results_hands.multi_hand_landmarks:
            for handLms in results_hands.multi_hand_landmarks:
                fingers = count_fingers(handLms)
                mp_draw.draw_landmarks(
                    frame, handLms, mp_hands.HAND_CONNECTIONS,
                    mp_drawing_styles.get_default_hand_landmarks_style(),
                    mp_drawing_styles.get_default_hand_connections_style()
                )

        # Display challenge message
        cv2.putText(frame, stage["message"], (10, 50),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 200, 255), 2)

        # Timer
        elapsed = time.time() - start_time
        cv2.putText(frame, f"Time Left: {int(TIME_LIMIT - elapsed)}s", (10, 90),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)

        # Check stage conditions
        ok = False
        if stage["type"] == "fingers" and fingers == stage["value"]:
            ok = True
        elif stage["type"] == "face" and expression == stage["value"]:
            ok = True
        elif stage["type"] == "combo":
            req_fingers, req_face = stage["value"]
            if fingers == req_fingers and expression == req_face:
                ok = True

        # Gesture detected → start 5-sec validation countdown
        if ok and gesture_detected_time is None:
            gesture_detected_time = time.time()

        if gesture_detected_time:
            validation_elapsed = time.time() - gesture_detected_time
            cv2.putText(frame, f"Validating... {int(5 - validation_elapsed)}s", (10, 130),
                        cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 0), 2)

            if validation_elapsed >= 5:
                cleared = True
                stage_cleared[i] = True
                print(f"Stage {i+1} cleared!")
                if arduino:
                    arduino.write(f"Stage {i+1} cleared\n".encode())
                time.sleep(2)

                # Loading next stage if not last
                if i < len(stages) - 1:
                    if arduino:
                        arduino.write(b"Loading next stage\n")
                    print("Loading next stage...")
                    time.sleep(2)
                break

        cv2.imshow("Gesture Access", frame)

        if elapsed > TIME_LIMIT:
            break
        if cv2.waitKey(1) & 0xFF == 27:
            break

    if not cleared:
        print(f"Stage {i+1} failed")
        if arduino:
            arduino.write(f"Stage {i+1} failed\n".encode())
        break

cap.release()
cv2.destroyAllWindows()

# ==========================
# Final decision
# ==========================
if all(stage_cleared):
    result = "Access Granted"
else:
    result = "Access Denied"

print("Final Result:", result)
if arduino:
    arduino.write((result + "\n").encode())

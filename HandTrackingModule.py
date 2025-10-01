import cv2
import time
import os
import requests
import threading
from concurrent.futures import ThreadPoolExecutor
import pyautogui
import HandTrackingModule as htm
from directkeys import PressKey, ReleaseKey

# ===================== FORZA GAME CONTROL =====================
def game():
    accelerator_key = 0x11  # W
    brake_key = 0x1F        # S
    left_key = 0x1E         # A
    right_key = 0x20        # D

    time.sleep(2.0)
    current_key_pressed = set()
    detector = htm.handDetector(detectionCon=0.7)
    video = cv2.VideoCapture(0)

    while True:
        keyPressed = False
        key_count = 0
        key_pressed = 0

        ret, image = video.read()
        if not ret:
            break

        image = cv2.flip(image, 1)
        image = cv2.GaussianBlur(image, (5, 5), 0)  # Gaussian Blur
        image = detector.findHands(image)
        handsInfo = detector.getHandsInfo(image, draw=True)

        if handsInfo:
            hand = handsInfo[0]
            total = hand['fingerCount']
            handType = hand['handType']

            if total == 0:
                cv2.putText(image, "BRAKE", (45, 375), cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 0, 255), 5)
                PressKey(brake_key)
                current_key_pressed.add(brake_key)
                key_pressed = brake_key
                keyPressed = True
                key_count += 1
            elif total == 5:
                cv2.putText(image, "ACCELERATE", (45, 375), cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 255, 0), 5)
                PressKey(accelerator_key)
                current_key_pressed.add(accelerator_key)
                key_pressed = accelerator_key
                keyPressed = True
                key_count += 1
            elif total == 1:
                cv2.putText(image, "LEFT", (45, 375), cv2.FONT_HERSHEY_SIMPLEX, 2, (255, 0, 0), 5)
                PressKey(left_key)
                current_key_pressed.add(left_key)
                key_pressed = left_key
                keyPressed = True
                key_count += 1
            elif total == 2:
                cv2.putText(image, "RIGHT", (45, 375), cv2.FONT_HERSHEY_SIMPLEX, 2, (255, 255, 0), 5)
                PressKey(right_key)
                current_key_pressed.add(right_key)
                key_pressed = right_key
                keyPressed = True
                key_count += 1

            cv2.putText(image, f"{handType} Hand", (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 255), 2)

        if not keyPressed and len(current_key_pressed) != 0:
            for key in current_key_pressed:
                ReleaseKey(key)
            current_key_pressed = set()
        elif key_count == 1 and len(current_key_pressed) == 2:
            for key in current_key_pressed:
                if key_pressed != key:
                    ReleaseKey(key)
            current_key_pressed = set()

        cv2.imshow("Forza Hand Control", image)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    video.release()
    cv2.destroyAllWindows()


# ===================== VOLUME CONTROL =====================
def volume():
    webcam = cv2.VideoCapture(0)
    detector = htm.handDetector(detectionCon=0.7)
    last_action_time = 0
    action_delay = 0.1

    while True:
        ret, image = webcam.read()
        if not ret:
            break
        image = cv2.flip(image, 1)
        image = cv2.GaussianBlur(image, (5, 5), 0)  # Gaussian Blur
        image = detector.findHands(image)
        handsInfo = detector.getHandsInfo(image, draw=True)

        if handsInfo:
            hand = handsInfo[0]
            lmList = hand['lmList']
            x1, y1 = lmList[4][1], lmList[4][2]
            x2, y2 = lmList[8][1], lmList[8][2]
            cv2.circle(image, (x1, y1), 8, (0, 0, 255), cv2.FILLED)
            cv2.circle(image, (x2, y2), 8, (0, 255, 255), cv2.FILLED)
            dist = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
            cv2.line(image, (x1, y1), (x2, y2), (0, 255, 0), 3)

            now = time.time()
            if now - last_action_time > action_delay:
                if dist > 80:
                    pyautogui.press("volumeup")
                    cv2.putText(image, "Volume UP", (50, 100), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
                    last_action_time = now
                elif dist < 30:
                    pyautogui.press("volumedown")
                    cv2.putText(image, "Volume DOWN", (50, 100), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
                    last_action_time = now

        cv2.imshow("Volume Control", image)
        if cv2.waitKey(10) & 0xFF == 27:
            break

    webcam.release()
    cv2.destroyAllWindows()


# ===================== ESP32 & BLYNK CONTROL =====================
def esp32():
    ESP32_IP = "http://192.168.147.52"
    BLYNK_AUTH_TOKEN = "x4aj6ucoGb31rUyFMrla3W80AOoxBKd4"
    BLYNK_URL = f"https://blynk.cloud/external/api/update?token={BLYNK_AUTH_TOKEN}"
    executor = ThreadPoolExecutor(max_workers=3)
    last_finger_count = -1
    last_update_time = 0
    UPDATE_INTERVAL = 0.2
    led_states = [0]*5

    folder_path = r"C:\Users\sujay\Desktop\HAND_RECOGNITION\finger images"
    overlay_list = []
    if os.path.exists(folder_path):
        for im_path in os.listdir(folder_path):
            img = cv2.imread(os.path.join(folder_path, im_path))
            if img is not None:
                overlay_list.append(cv2.resize(img, (160, 120)))

    detector = htm.handDetector(detectionCon=0.8, maxHands=1)
    video = cv2.VideoCapture(0)
    video.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    video.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    def send_to_esp(finger_count):
        try:
            requests.get(f"{ESP32_IP}/update?count={finger_count}", timeout=1)
        except:
            pass

    def send_to_blynk(led_number):
        try:
            for i in range(5):
                requests.get(f"{BLYNK_URL}&V{i}=0", timeout=0.5)
            if 1 <= led_number <= 5:
                requests.get(f"{BLYNK_URL}&V{led_number-1}=1", timeout=0.5)
        except:
            pass

    def update_devices(finger_count):
        nonlocal last_finger_count, last_update_time
        now = time.time()
        if finger_count != last_finger_count and now - last_update_time >= UPDATE_INTERVAL:
            executor.submit(send_to_esp, finger_count)
            executor.submit(send_to_blynk, finger_count)
            last_finger_count = finger_count
            last_update_time = now

    while True:
        ret, frame = video.read()
        if not ret:
            break
        frame = cv2.flip(frame, 1)
        frame = cv2.GaussianBlur(frame, (5, 5), 0)  # Gaussian Blur
        frame = detector.findHands(frame)
        handsInfo = detector.getHandsInfo(frame, draw=True)
        if handsInfo:
            hand = handsInfo[0]
            finger_count = hand['fingerCount']
            update_devices(finger_count)
            if 0 < finger_count <= len(overlay_list):
                overlay = overlay_list[finger_count-1]
                h, w, _ = overlay.shape
                frame[0:h, 0:w] = overlay
            cv2.putText(frame, f'Fingers: {finger_count}', (20, 460), cv2.FONT_HERSHEY_COMPLEX, 0.8, (0,255,0),2)
        else:
            cv2.putText(frame, 'No Hand Detected', (20, 460), cv2.FONT_HERSHEY_COMPLEX, 0.8, (0,0,255),2)

        cv2.imshow("ESP32 & Blynk Control", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    video.release()
    cv2.destroyAllWindows()


# ===================== MEDIA CONTROL =====================
def med():
    webcam = cv2.VideoCapture(0)
    detector = htm.handDetector(detectionCon=0.7, maxHands=1)
    last_action_time, last_volume_time = 0, 0
    action_delay, volume_delay = 0.5, 0.1
    MIRROR_VIEW, LABEL_HAND_CORRECT = True, True

    def corrected_hand_label(label):
        if not LABEL_HAND_CORRECT:
            return label
        lab = label.lower()
        return "Right Hand" if lab.startswith("left") else "Left Hand" if lab.startswith("right") else label

    while True:
        ret, image = webcam.read()
        if not ret: break
        if MIRROR_VIEW:
            image = cv2.flip(image, 1)
        image = cv2.GaussianBlur(image, (5, 5), 0)  # Gaussian Blur
        image = detector.findHands(image)
        handsInfo = detector.getHandsInfo(image, draw=False)
        now = time.time()

        if handsInfo:
            hand = handsInfo[0]
            fingerCount = hand['fingerCount']
            shown_type = corrected_hand_label(hand.get('handType', 'Hand'))

            if fingerCount == 0 and now - last_action_time > action_delay:
                pyautogui.press('space'); last_action_time = now
                cv2.putText(image,"PLAY/PAUSE",(50,100),cv2.FONT_HERSHEY_SIMPLEX,1,(0,255,255),2)
            elif fingerCount == 1 and now - last_volume_time > volume_delay:
                pyautogui.press('volumeup'); last_volume_time = now
                cv2.putText(image,"VOLUME UP",(50,100),cv2.FONT_HERSHEY_SIMPLEX,1,(0,255,0),2)
            elif fingerCount == 2 and now - last_volume_time > volume_delay:
                pyautogui.press('volumedown'); last_volume_time = now
                cv2.putText(image,"VOLUME DOWN",(50,100),cv2.FONT_HERSHEY_SIMPLEX,1,(0,0,255),2)
            elif fingerCount == 3 and now - last_action_time > action_delay:
                pyautogui.press('right'); last_action_time = now
                cv2.putText(image,"FORWARD 10s",(50,100),cv2.FONT_HERSHEY_SIMPLEX,1,(255,255,0),2)
            elif fingerCount == 4 and now - last_action_time > action_delay:
                pyautogui.press('left'); last_action_time = now
                cv2.putText(image,"BACKWARD 10s",(50,100),cv2.FONT_HERSHEY_SIMPLEX,1,(255,0,255),2)
            elif fingerCount == 5 and now - last_action_time > action_delay:
                pyautogui.press('f'); last_action_time = now
                cv2.putText(image,"FULLSCREEN",(50,100),cv2.FONT_HERSHEY_SIMPLEX,1,(0,165,255),2)

            cv2.putText(image,f"{shown_type} - {fingerCount} fingers",(50,50),cv2.FONT_HERSHEY_SIMPLEX,1,(255,0,255),2)
        else:
            cv2.putText(image,"No hand detected",(50,50),cv2.FONT_HERSHEY_SIMPLEX,1,(0,0,255),2)

        cv2.putText(image,"ESC to exit",(10,image.shape[0]-10),cv2.FONT_HERSHEY_SIMPLEX,0.5,(255,255,255),1)
        cv2.imshow("YouTube Media Control", image)
        if cv2.waitKey(10) & 0xFF == 27:
            break

    webcam.release()
    cv2.destroyAllWindows()


# ===================== AUGMENTED LED CONTROL =====================
def augmented():
    BLYNK_AUTH_TOKEN = "x4aj6ucoGb31rUyFMrla3W80AOoxBKd4"
    LED_COUNT = 5
    detector = htm.handDetector(detectionCon=0.8, maxHands=1)
    video = cv2.VideoCapture(0)
    video.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    video.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    prev_x, prev_y, current_led = 0, 0, 0
    FRAME_W, FRAME_H = 640, 480
    ZONE_WIDTH = FRAME_W // LED_COUNT

    def send_led_state_async(led_number):
        def task():
            for i in range(LED_COUNT):
                try: requests.get(f"https://blynk.cloud/external/api/update?token={BLYNK_AUTH_TOKEN}&pin=V{i}&value=0",timeout=1)
                except: pass
            if 1 <= led_number <= LED_COUNT:
                try: requests.get(f"https://blynk.cloud/external/api/update?token={BLYNK_AUTH_TOKEN}&pin=V{led_number-1}&value=1",timeout=1)
                except: pass
        threading.Thread(target=task, daemon=True).start()

    while True:
        ret, frame = video.read()
        if not ret: continue
        frame = cv2.flip(frame, 1)
        frame = cv2.GaussianBlur(frame, (5, 5), 0)  # Gaussian Blur
        new_led = 0
        handsInfo = None
        try:
            frame = detector.findHands(frame, draw=False)
            handsInfo = detector.getHandsInfo(frame, draw=False)
        except: handsInfo = None

        if handsInfo:
            hand = handsInfo[0]
            lmList = hand['lmList']
            if lmList:
                point = lmList[8]  # index fingertip
                x, y = (point[1], point[2]) if len(point)==3 else (point[0], point[1])
                x, y = int(x), int(y)
                alpha = 0.3
                smooth_x = int(prev_x * (1 - alpha) + x * alpha)
                smooth_y = int(prev_y * (1 - alpha) + y * alpha)
                prev_x, prev_y = smooth_x, smooth_y
                cv2.circle(frame, (smooth_x, smooth_y), 15, (255,0,0), cv2.FILLED)
                if 0 <= smooth_x < FRAME_W: new_led = smooth_x // ZONE_WIDTH + 1

        if new_led != current_led:
            current_led = new_led
            send_led_state_async(current_led)

        for i in range(LED_COUNT):
            x_start = i * ZONE_WIDTH
            color = (0,255,0) if (i+1==current_led) else (100,100,100)
            thickness = 5 if (i+1==current_led) else 2
            cv2.rectangle(frame,(x_start,0),(x_start+ZONE_WIDTH,FRAME_H),color,thickness)
            cv2.putText(frame,f"LED {i+1}",(x_start+20,50),cv2.FONT_HERSHEY_SIMPLEX,0.9,(0,0,0),2)

        cv2.imshow("Hand Control - LED Selector", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'): break

    for i in range(LED_COUNT):
        try: requests.get(f"https://blynk.cloud/external/api/update?token={BLYNK_AUTH_TOKEN}&pin=V{i}&value=0",timeout=1)
        except: pass
    video.release()
    cv2.destroyAllWindows()
   


# ===================== MAIN MENU =====================
if __name__ == "__main__":
    while True:
        print("\nSelect Module to Run:")
        print("1. Forza Game Control")
        print("2. Volume Control")
        print("3. ESP32 & Blynk Control")
        print("4. YouTube Media Control")
        print("5. Augmented LED Control")
        print("0. Exit")
        choice = input("Enter choice: ").strip()
        if choice == '1': game()
        elif choice == '2': volume()
        elif choice == '3': esp32()
        elif choice == '4': med()
        elif choice == '5': augmented()
        elif choice == '0': break
        else: print("Invalid choice!")

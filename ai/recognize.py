from deepface import DeepFace
import cv2

cap = cv2.VideoCapture(0)

dataset_path = "dataset"

while True:
    ret, frame = cap.read()

    try:
        result = DeepFace.find(
            img_path=frame,
            db_path=dataset_path,
            enforce_detection=False
        )

        if len(result[0]) > 0:
            name = result[0].iloc[0]["identity"].split("\\")[1]
            print("Detected:", name)
        else:
            print("Unknown")

    except:
        print("No face detected")

    cv2.imshow("Login", frame)

    if cv2.waitKey(1) == 27:
        break

cap.release()
cv2.destroyAllWindows()
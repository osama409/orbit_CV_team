"""
ORBIT Drone - YOLO Model Training Script
ICMTC 2026 Multi-Rotors Challenge - Mission 2 (Flag Reconnaissance)

Run this script to train your detector:
    python train_yolo.py
Or customize via CLI:
    python train_yolo.py --data data/orbit_flags_dataset/dataset.yaml --imgsz 1280 --epochs 60
"""
import argparse
import sys
from pathlib import Path


def train(data_yaml: str, model_name: str, epochs: int, imgsz: int, batch: int):
    try:
        from ultralytics import YOLO
    except ImportError:
        print("[!] Ultralytics is not installed. Please install it first:")
        print("    pip install ultralytics")
        sys.exit(1)

    yaml_path = Path(data_yaml).resolve()
    if not yaml_path.exists():
        print(f"[!] Dataset config not found at: {yaml_path}")
        sys.exit(1)

    print(f"[*] Starting YOLO training with dataset: {yaml_path}")
    print(f"[*] Base model: {model_name} | imgsz={imgsz} | epochs={epochs} | batch={batch}")

    model = YOLO(model_name)

    model.train(
        data=str(yaml_path),
        epochs=epochs,
        imgsz=imgsz,
        batch=batch,
        name="orbit_flag_detector",
        project="runs/detect",
        device="0" if sys.platform != "darwin" else "cpu",
        plots=True,
    )
    print("\n[✔] Training completed successfully!")
    print("[✔] Model weights saved at: runs/detect/orbit_flag_detector/weights/best.pt")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ORBIT UAV YOLO Flag Detector Training")
    parser.add_argument("--data", type=str, default="data/orbit_flags_dataset/dataset.yaml")
    parser.add_argument("--model", type=str, default="yolov8n.pt")
    parser.add_argument("--epochs", type=int, default=60)
    parser.add_argument("--imgsz", type=int, default=1280)
    parser.add_argument("--batch", type=int, default=8)
    args = parser.parse_args()
    train(args.data, args.model, args.epochs, args.imgsz, args.batch)

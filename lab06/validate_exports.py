"""Evaluate the Lab 06 exports on the split used by train_tiny_model.py."""

from pathlib import Path

import numpy as np
from ai_edge_litert.interpreter import Interpreter

from train_tiny_model import load


def evaluate(model_path, features, labels):
    interpreter = Interpreter(model_path=str(model_path))
    interpreter.allocate_tensors()
    input_tensor = interpreter.get_input_details()[0]
    output_tensor = interpreter.get_output_details()[0]
    input_scale, input_zero = input_tensor["quantization"]
    output_scale, output_zero = output_tensor["quantization"]

    correct = 0
    for feature, label in zip(features, labels, strict=True):
        if input_scale:
            limits = np.iinfo(input_tensor["dtype"])
            feature = np.clip(
                np.rint(feature / input_scale) + input_zero, limits.min, limits.max
            )
        sample = feature.astype(input_tensor["dtype"]).reshape(input_tensor["shape"])
        interpreter.set_tensor(input_tensor["index"], sample)
        interpreter.invoke()
        probability = float(interpreter.get_tensor(output_tensor["index"]).item())
        if output_scale:
            probability = (probability - output_zero) * output_scale
        correct += int((probability >= 0.5) == (label >= 0.5))
    return correct


def main():
    lab_dir = Path(__file__).resolve().parent
    features, labels = load(str(lab_dir / "data"))
    n_val = max(1, len(features) // 5)
    indices = np.random.default_rng(0).permutation(len(features))[:n_val]
    for name in ("float32", "int8"):
        model_path = lab_dir / "models" / f"model_{name}.tflite"
        correct = evaluate(model_path, features[indices], labels[indices])
        print(f"{name}: {correct}/{n_val} ({correct / n_val:.2%})")


if __name__ == "__main__":
    main()

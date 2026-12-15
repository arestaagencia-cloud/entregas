#!/bin/sh
# Modelos de uso comercial: YuNet (MIT, OpenCV Zoo) e AuraFace v1 (Apache 2.0, fal no Hugging Face)
set -e
D=${MODELOS:-modelos}; mkdir -p "$D"
[ -s "$D/yunet.onnx" ] || curl -sfL -o "$D/yunet.onnx" https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx
[ -s "$D/glintr100.onnx" ] || curl -sfL -o "$D/glintr100.onnx" https://huggingface.co/fal/AuraFace-v1/resolve/main/glintr100.onnx
ls -la "$D"

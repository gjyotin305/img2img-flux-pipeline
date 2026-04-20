#!/usr/bin/env bash
set -euo pipefail

source /home/b22ai063/img2img-flux-pipeline/.venv/bin/activate

HOST="http://localhost:7894"
USERNAME="testuser"
PASSWORD="testpass"
INPUT_IMAGE="${1:-test_input.png}"
N_PARALLEL=5

# Sign up (ignore error if user already exists)
curl -s -o /dev/null -X POST "$HOST/auth/signup" \
  -H "Content-Type: application/json" \
  -d "{\"username\":\"$USERNAME\",\"password\":\"$PASSWORD\"}" || true

# Login and extract token
TOKEN=$(curl -s -X POST "$HOST/auth/login" \
  -H "Content-Type: application/json" \
  -d "{\"username\":\"$USERNAME\",\"password\":\"$PASSWORD\"}" \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['token'])")

echo "Token: $TOKEN"

# Encode input image as base64
if [[ ! -f "$INPUT_IMAGE" ]]; then
  echo "Input image '$INPUT_IMAGE' not found. Creating a placeholder 512x512 PNG..."
  python3 -c "
from PIL import Image
img = Image.new('RGB', (512, 512), color=(100, 149, 237))
img.save('test_input.png')
"
  INPUT_IMAGE="test_input.png"
fi

IMAGE_B64=$(base64 -w 0 "$INPUT_IMAGE")

run_request() {
  local idx=$1
  echo "[$idx] Sending request..."
  curl -s -X POST "$HOST/generate" \
    -H "Content-Type: application/json" \
    -d "{
      \"prompt\": \"a photo of a futuristic city at sunset\",
      \"image_b64\": \"$IMAGE_B64\",
      \"strength\": 0.75,
      \"num_inference_steps\": 20,
      \"guidance_scale\": 4.0,
      \"seed\": $((42 + idx)),
      \"width\": 512,
      \"height\": 512,
      \"token\": \"$TOKEN\"
    }" \
    --output "test_output_${idx}.png"
  echo "[$idx] Saved to test_output_${idx}.png"
}

export -f run_request
export HOST IMAGE_B64 TOKEN

echo "Firing $N_PARALLEL concurrent /generate requests..."

BATCH_SIZE=5
pids=()

for i in $(seq 1 $N_PARALLEL); do
  run_request "$i" &
  pids+=($!)

  # Wait for the current batch to finish before starting the next
  if (( i % BATCH_SIZE == 0 )); then
    for pid in "${pids[@]}"; do wait "$pid"; done
    pids=()
  fi
done

# Wait for any remaining requests
for pid in "${pids[@]}"; do wait "$pid"; done

echo "All $N_PARALLEL requests complete."

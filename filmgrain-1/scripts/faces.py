"""Face boxes via OpenCV YuNet (opencv_zoo face_detection_yunet_2023mar.onnx, MIT licence).

OpenCV 5 ships no Haar cascades, and YuNet's model is not bundled: it is fetched once from the
OpenCV model zoo into ~/.cache/filmgrain1/ and checked against a pinned SHA-256.
"""
import os, hashlib, urllib.request, cv2, numpy as np
URL = ('https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/'
       'face_detection_yunet/face_detection_yunet_2023mar.onnx')
SHA256 = '8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4'
MODEL = os.environ.get('YUNET_MODEL', os.path.join(
    os.environ.get('XDG_CACHE_HOME', os.path.expanduser('~/.cache')), 'filmgrain1',
    'face_detection_yunet_2023mar.onnx'))

def model_path():
    if not os.path.exists(MODEL):
        os.makedirs(os.path.dirname(MODEL), exist_ok=True)
        tmp = MODEL + '.part'
        urllib.request.urlretrieve(URL, tmp)
        if hashlib.sha256(open(tmp, 'rb').read()).hexdigest() != SHA256:
            os.remove(tmp)
            raise RuntimeError('YuNet download failed its SHA-256 check; not using it')
        os.replace(tmp, MODEL)
    return MODEL

def detect(img_bgr, score=0.8, max_side=1400):
    h, w = img_bgr.shape[:2]; s = min(1.0, max_side / max(h, w))
    small = cv2.resize(img_bgr, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA) if s < 1 else img_bgr
    det = cv2.FaceDetectorYN.create(model_path(), '', (small.shape[1], small.shape[0]), score, 0.3, 5000)
    _, faces = det.detect(small)
    out = []
    for f in (faces if faces is not None else []):
        x, y, fw, fh = (f[:4] / s).astype(int)
        out.append((max(0, x), max(0, y), fw, fh, float(f[-1])))
    return out
def face_L(img_bgr, boxes, q=75):
    """L* percentile q of the central half of each face box (skin, not hair or background).
    q=75 reads the lit side of a side-lit face, which is what exposure is judged on."""
    L = cv2.cvtColor(img_bgr.astype(np.float32) / 255, cv2.COLOR_BGR2Lab)[:, :, 0]
    vals = []
    for x, y, fw, fh, sc in boxes:
        c = L[y + fh // 4:y + 3 * fh // 4, x + fw // 4:x + 3 * fw // 4]
        if c.size: vals.append(float(np.percentile(c, q)))
    return vals
if __name__ == '__main__':
    import sys
    for p in sys.argv[1:]:
        im = cv2.imread(p); b = detect(im)
        print(f'{os.path.basename(p):<28} faces={len(b)} L*={[round(v, 1) for v in face_L(im, b)]} '
              f'size%={[round(100 * bb[3] / im.shape[0], 1) for bb in b]}')

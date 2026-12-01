(() => {
  const video = document.getElementById("webcam");
  const canvas = document.getElementById("stage");
  const ctx = canvas.getContext("2d", { willReadFrequently: true });

  const statusPill = document.getElementById("status-pill");
  const notifBody = document.getElementById("notif-body");
  const togglePanelBtn = document.getElementById("toggle-panel-btn");
  const stepPanels = Array.from(document.querySelectorAll(".notif-step"));

  const fallback = document.getElementById("camera-fallback");
  const fallbackMessage = document.getElementById("fallback-message");
  const retryCameraBtn = document.getElementById("retry-camera-btn");
  const countdownOverlay = document.getElementById("countdown-overlay");
  const countdownNumber = document.getElementById("countdown-number");

  const captureTimerBtn = document.getElementById("capture-timer-btn");
  const captureNowBtn = document.getElementById("capture-now-btn");
  const step2BackBtn = document.getElementById("step2-back-btn");
  const step2NextBtn = document.getElementById("step2-next-btn");
  const step3BackBtn = document.getElementById("step3-back-btn");
  const recaptureBtn = document.getElementById("recapture-btn");
  const ghostBtn = document.getElementById("ghost-btn");
  const toleranceSlider = document.getElementById("tolerance-slider");
  const colorButtons = Array.from(document.querySelectorAll(".color-btn"));

  const offscreen = document.createElement("canvas");
  const offCtx = offscreen.getContext("2d", { willReadFrequently: true });

  let backgroundData = null;
  let activeColor = "red";
  let ghostMode = false;
  let sensitivity = 1.0;
  let timerId = null;
  let currentStep = 1;

  // HSV thresholds in OpenCV scale: H [0..179], S [0..255], V [0..255]
  const PRESETS = {
    red: [
      { hMin: 0, hMax: 12, sMin: 110, vMin: 60 },
      { hMin: 168, hMax: 179, sMin: 110, vMin: 60 },
    ],
    green: [{ hMin: 35, hMax: 85, sMin: 75, vMin: 55 }],
    blue: [{ hMin: 95, hMax: 132, sMin: 90, vMin: 60 }],
  };

  function showStep(stepNumber) {
    currentStep = stepNumber;
    stepPanels.forEach((panel) => {
      panel.hidden = Number(panel.dataset.step) !== stepNumber;
    });

    if (stepNumber === 1) {
      statusPill.textContent = "STEP 1 OF 3 · CAPTURE BACKGROUND";
    } else if (stepNumber === 2) {
      statusPill.textContent = `STEP 2 OF 3 · ${activeColor.toUpperCase()} CLOTH`;
    } else {
      statusPill.textContent = `STEP 3 OF 3 · CLOAK ACTIVE (${activeColor.toUpperCase()})`;
    }
  }

  function rgbToHsvOpenCV(r, g, b) {
    const rn = r / 255;
    const gn = g / 255;
    const bn = b / 255;
    const max = Math.max(rn, gn, bn);
    const min = Math.min(rn, gn, bn);
    const delta = max - min;

    let h = 0;
    if (delta !== 0) {
      if (max === rn) {
        h = 60 * (((gn - bn) / delta) % 6);
      } else if (max === gn) {
        h = 60 * ((bn - rn) / delta + 2);
      } else {
        h = 60 * ((rn - gn) / delta + 4);
      }
      if (h < 0) h += 360;
    }

    const s = max === 0 ? 0 : (delta / max) * 255;
    const v = max * 255;
    return [h / 2, s, v];
  }

  function matchesCloak(h, s, v) {
    const ranges = PRESETS[activeColor];
    const sFloor = Math.max(25, Math.round(ranges[0].sMin / sensitivity));
    const vFloor = Math.max(20, Math.round(ranges[0].vMin / sensitivity));
    const hPad = Math.round((sensitivity - 1) * 8);

    for (let i = 0; i < ranges.length; i++) {
      const r = ranges[i];
      const hMin = Math.max(0, r.hMin - hPad);
      const hMax = Math.min(179, r.hMax + hPad);
      if (h >= hMin && h <= hMax && s >= sFloor && v >= vFloor) {
        return true;
      }
    }
    return false;
  }

  function captureBackground() {
    if (!video.videoWidth || !video.videoHeight) return;
    offscreen.width = canvas.width;
    offscreen.height = canvas.height;
    offCtx.save();
    offCtx.scale(-1, 1);
    offCtx.drawImage(video, -offscreen.width, 0, offscreen.width, offscreen.height);
    offCtx.restore();
    backgroundData = offCtx.getImageData(0, 0, offscreen.width, offscreen.height);
    showStep(2);
  }

  function startCountdownCapture() {
    if (timerId) clearInterval(timerId);
    let remaining = 3;
    countdownNumber.textContent = String(remaining);
    countdownOverlay.hidden = false;

    timerId = setInterval(() => {
      remaining -= 1;
      if (remaining <= 0) {
        clearInterval(timerId);
        timerId = null;
        countdownOverlay.hidden = true;
        captureBackground();
      } else {
        countdownNumber.textContent = String(remaining);
      }
    }, 1000);
  }

  function renderFrame() {
    if (video.readyState >= 2 && video.videoWidth > 0) {
      if (canvas.width !== video.videoWidth || canvas.height !== video.videoHeight) {
        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;
      }

      ctx.save();
      ctx.scale(-1, 1);
      ctx.drawImage(video, -canvas.width, 0, canvas.width, canvas.height);
      ctx.restore();

      if (
        backgroundData &&
        backgroundData.width === canvas.width &&
        backgroundData.height === canvas.height
      ) {
        const frame = ctx.getImageData(0, 0, canvas.width, canvas.height);
        const f = frame.data;
        const b = backgroundData.data;
        const alpha = ghostMode ? 0.55 : 1.0;
        const invAlpha = 1.0 - alpha;

        for (let i = 0; i < f.length; i += 4) {
          const [h, s, v] = rgbToHsvOpenCV(f[i], f[i + 1], f[i + 2]);
          if (matchesCloak(h, s, v)) {
            if (ghostMode) {
              f[i] = f[i] * invAlpha + b[i] * alpha;
              f[i + 1] = f[i + 1] * invAlpha + b[i + 1] * alpha;
              f[i + 2] = f[i + 2] * invAlpha + b[i + 2] * alpha;
            } else {
              f[i] = b[i];
              f[i + 1] = b[i + 1];
              f[i + 2] = b[i + 2];
            }
          }
        }
        ctx.putImageData(frame, 0, 0);
      }
    }
    requestAnimationFrame(renderFrame);
  }

  async function initCamera() {
    fallback.hidden = true;
    statusPill.textContent = "STEP 1 OF 3 · REQUESTING CAMERA";
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user", width: { ideal: 1280 }, height: { ideal: 720 } },
        audio: false,
      });
      video.srcObject = stream;
      await video.play();
      showStep(1);
    } catch (err) {
      fallbackMessage.textContent =
        "Camera access was blocked or no webcam was found. Allow camera access and try again.";
      fallback.hidden = false;
      statusPill.textContent = "CAMERA UNAVAILABLE";
    }
  }

  togglePanelBtn.addEventListener("click", () => {
    const collapsed = !notifBody.hidden;
    notifBody.hidden = collapsed;
    togglePanelBtn.textContent = collapsed ? "Expand" : "Minimize";
  });

  captureNowBtn.addEventListener("click", captureBackground);
  captureTimerBtn.addEventListener("click", startCountdownCapture);
  retryCameraBtn.addEventListener("click", initCamera);

  step2BackBtn.addEventListener("click", () => showStep(1));
  step2NextBtn.addEventListener("click", () => showStep(3));
  step3BackBtn.addEventListener("click", () => showStep(2));
  recaptureBtn.addEventListener("click", () => showStep(1));

  colorButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      activeColor = btn.dataset.color;
      colorButtons.forEach((b) => b.classList.toggle("is-active", b === btn));
      showStep(currentStep);
    });
  });

  ghostBtn.addEventListener("click", () => {
    ghostMode = !ghostMode;
    ghostBtn.setAttribute("aria-pressed", String(ghostMode));
    ghostBtn.classList.toggle("is-active", ghostMode);
    ghostBtn.textContent = `Ghost Mode: ${ghostMode ? "On" : "Off"}`;
  });

  toleranceSlider.addEventListener("input", () => {
    sensitivity = parseFloat(toleranceSlider.value);
  });

  initCamera();
  requestAnimationFrame(renderFrame);
})();

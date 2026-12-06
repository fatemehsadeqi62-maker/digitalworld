(() => {
  // Receipt preview and drag/drop: preserved from the previous version.
  const input = document.getElementById("receipt");
  const zone = document.getElementById("dropzone");
  if (input && zone) {
    const name = document.getElementById("file-name");
    const preview = document.getElementById("preview");
    const show = file => {
      if (!file) return;
      if (name) name.textContent = file.name;
      if (preview && file.type.startsWith("image/")) {
        if (preview.dataset.objectUrl) URL.revokeObjectURL(preview.dataset.objectUrl);
        const objectUrl = URL.createObjectURL(file);
        preview.src = objectUrl;
        preview.dataset.objectUrl = objectUrl;
        preview.hidden = false;
      }
    };
    input.addEventListener("change", () => show(input.files[0]));
    zone.addEventListener("dragover", event => {
      event.preventDefault();
      zone.classList.add("dragging");
    });
    zone.addEventListener("dragleave", () => zone.classList.remove("dragging"));
    zone.addEventListener("drop", event => {
      event.preventDefault();
      zone.classList.remove("dragging");
      if (event.dataTransfer.files.length) {
        input.files = event.dataTransfer.files;
        show(input.files[0]);
      }
    });
  }

  // Subtle hacker-style code rain. Green/yellow accents are limited to this layer.
  const canvas = document.getElementById("matrix-canvas");
  if (!canvas || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  const glyphs = "01アイウエオカキクケコサシスセソ<>[]{};/";
  let columns = [];
  let width = 0;
  let height = 0;
  let frame = 0;

  function resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
    width = window.innerWidth;
    height = window.innerHeight;
    canvas.width = Math.floor(width * dpr);
    canvas.height = Math.floor(height * dpr);
    canvas.style.width = width + "px";
    canvas.style.height = height + "px";
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    columns = Array.from({ length: Math.ceil(width / 24) }, () => Math.random() * -height / 16);
  }

  function draw() {
    frame++;
    if (frame % 2 !== 0) {
      requestAnimationFrame(draw);
      return;
    }
    ctx.fillStyle = "rgba(5, 7, 12, 0.10)";
    ctx.fillRect(0, 0, width, height);
    ctx.font = "12px monospace";
    columns.forEach((y, i) => {
      const char = glyphs[Math.floor(Math.random() * glyphs.length)];
      const accent = Math.random();
      ctx.fillStyle = accent > 0.985 ? "rgba(255, 220, 90, .62)" :
        accent > 0.82 ? "rgba(57, 255, 117, .42)" : "rgba(57, 255, 117, .20)";
      ctx.fillText(char, i * 24, y * 16);
      if (y * 16 > height && Math.random() > 0.975) columns[i] = 0;
      else columns[i] = y + 0.55;
    });
    requestAnimationFrame(draw);
  }

  resize();
  window.addEventListener("resize", resize, { passive: true });
  requestAnimationFrame(draw);
})();

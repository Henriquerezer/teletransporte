// Efeito de teletransporte: o vídeo se fatia, tremula e some num clarão.
// No reaparecimento, o caminho inverso.
//
// Enquanto você está sumido, a extensão entrega ao Meet um quadro liso, sem
// ninguém. O efeito de plano de fundo do Meet não encontra pessoa nenhuma e
// preenche o quadro inteiro com o fundo escolhido.
//
// Com TELEPORT_DEBUG ligado no backend, o estado traz as caixas detectadas,
// que são desenhadas por cima do vídeo.

class TeleportEffect {
  static DURATION_MS = 700;
  static SLICES = 14;
  static MAX_SHIFT = 0.08; // deslocamento máximo das fatias, em larguras
  static FLASH_COLOR = "220, 240, 255";
  static EMPTY_COLOR = "rgb(128, 128, 128)";
  static BOX_COLORS = { face: "#3b82f6", hand: "#facc15", gesture: "#22c55e" };
  static BOX_LINE_WIDTH = 0.006; // em larguras do frame

  visible = true;
  transitionStart = -Infinity;
  canvas = null;

  // Recebe o frame da câmera e devolve o frame que o Meet deve transmitir.
  apply(frame, state, now) {
    this.track(state, now);

    const progress = this.progress(now);
    const boxes = state.boxes ?? [];
    const idle = progress >= 1;
    if (this.visible && idle && boxes.length === 0) {
      return frame;
    }

    const canvas = this.canvasFor(frame);
    const ctx = canvas.getContext("2d");
    if (this.visible && idle) {
      ctx.drawImage(frame, 0, 0);
    } else {
      this.draw(ctx, frame, progress);
    }
    this.drawBoxes(ctx, boxes);

    const output = new VideoFrame(canvas, { timestamp: frame.timestamp });
    frame.close();
    return output;
  }

  track(state, now) {
    if (state.visible !== this.visible) {
      this.visible = state.visible;
      this.transitionStart = now;
    }
  }

  progress(now) {
    return Math.min((now - this.transitionStart) / TeleportEffect.DURATION_MS, 1);
  }

  canvasFor(frame) {
    const { displayWidth: width, displayHeight: height } = frame;
    if (this.canvas?.width !== width || this.canvas?.height !== height) {
      this.canvas = new OffscreenCanvas(width, height);
    }
    return this.canvas;
  }

  draw(ctx, frame, progress) {
    const { width, height } = ctx.canvas;
    // Quanto da pessoa aparece (0 a 1) e a força do efeito, máxima no meio.
    const presence = this.visible ? progress : 1 - progress;
    const intensity = Math.sin(Math.PI * progress);

    ctx.fillStyle = TeleportEffect.EMPTY_COLOR;
    ctx.fillRect(0, 0, width, height);
    if (presence > 0) {
      ctx.globalAlpha = presence * (0.6 + 0.4 * Math.random());
      this.drawSlices(ctx, frame, width, height, intensity);
      ctx.globalAlpha = 1;
    }
    if (intensity > 0) {
      ctx.fillStyle = `rgba(${TeleportEffect.FLASH_COLOR}, ${0.8 * intensity})`;
      ctx.fillRect(0, 0, width, height);
    }
  }

  drawSlices(ctx, frame, width, height, intensity) {
    const sliceHeight = Math.ceil(height / TeleportEffect.SLICES);
    const maxShift = TeleportEffect.MAX_SHIFT * width * intensity;
    for (let y = 0; y < height; y += sliceHeight) {
      const shift = (Math.random() * 2 - 1) * maxShift;
      ctx.drawImage(frame, 0, y, width, sliceHeight, shift, y, width, sliceHeight);
    }
  }

  // As caixas chegam normalizadas (0 a 1); azul = rosto, amarelo = mão,
  // verde = mão fazendo o gesto.
  drawBoxes(ctx, boxes) {
    const { width, height } = ctx.canvas;
    ctx.lineWidth = Math.max(2, TeleportEffect.BOX_LINE_WIDTH * width);
    for (const box of boxes) {
      ctx.strokeStyle = TeleportEffect.BOX_COLORS[box.label] ?? "white";
      ctx.strokeRect(
        box.x * width,
        box.y * height,
        box.width * width,
        box.height * height,
      );
    }
  }
}

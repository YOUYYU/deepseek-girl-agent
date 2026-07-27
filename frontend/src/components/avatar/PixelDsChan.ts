import * as PIXI from "pixi.js";

export const PIXEL_EXPRESSIONS = [
  "neutral",
  "happy",
  "excited",
  "sad",
  "curious",
  "skeptical",
  "bitter",
  "smug",
  "surprised",
  "thinking",
  "success",
] as const;
export type PixelExpression = (typeof PIXEL_EXPRESSIONS)[number];
export type AvatarPresentation = "full" | "peek-left";

const SPRITE_HEIGHT = 181;
const FACE_SKIN = 0xfcead9;
const FACE_INK = 0x131424;
const IRIS_DARK = 0x17445f;
const IRIS_MID = 0x238db2;
const IRIS_LIGHT = 0x66d4df;
const BLUSH = 0xf3a79c;
const CORAL = 0xf06a73;
const LEMON = 0xf3d34a;
const BODY_FRAME_DURATION_MS = 260;
const TAIL_FRAME_DURATION_MS = 160;
const BODY_FRAME_SEQUENCE = [0, 0, 0, 0, 1, 2, 2, 1, 0, 0, 0, 0] as const;
const BODY_FRAME_LIFTS = [0, 1, 3] as const;
const TAIL_FRAME_SEQUENCE = [
  0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3,
  2, 1,
] as const;

const rect = (
  graphics: PIXI.Graphics,
  x: number,
  y: number,
  width: number,
  height: number,
  color: number,
  alpha = 1,
) => graphics.rect(x, y, width, height).fill({ color, alpha });

const poly = (
  graphics: PIXI.Graphics,
  points: number[],
  color: number,
  alpha = 1,
) => graphics.poly(points).fill({ color, alpha });

export class PixelDsChan extends PIXI.Container {
  private readonly character = new PIXI.Container();
  private readonly facialFeatures = new PIXI.Container();
  private readonly body: PIXI.Sprite;
  private readonly tail: PIXI.Sprite;
  private readonly shadow = new PIXI.Graphics();
  private readonly leftEye = new PIXI.Container();
  private readonly rightEye = new PIXI.Container();
  private readonly leftPupil = new PIXI.Graphics();
  private readonly rightPupil = new PIXI.Graphics();
  private readonly closedEyes = new PIXI.Graphics();
  private readonly expressionEyes = new PIXI.Graphics();
  private readonly leftBrow = new PIXI.Graphics();
  private readonly rightBrow = new PIXI.Graphics();
  private readonly mouth = new PIXI.Graphics();
  private readonly cheeks = new PIXI.Graphics();
  private readonly sparkle = new PIXI.Graphics();
  private pointerX = 0;
  private pointerY = 0;
  private pupilX = 0;
  private pupilY = 0;
  private mouthRatio = 0;
  private expression: PixelExpression = "neutral";
  private reducedMotion = false;
  private presentation: AvatarPresentation = "full";
  private nextBlinkAt = performance.now() + 2400;
  private blinkUntil = 0;
  private lastBodyFrame = -1;
  private lastTailFrame = -1;
  private expressionStartedAt = performance.now();

  constructor(
    private readonly canvas: HTMLCanvasElement,
    private readonly bodyTextures: PIXI.Texture[],
    private readonly tailTextures: PIXI.Texture[],
  ) {
    super();
    this.sortableChildren = true;
    this.character.sortableChildren = true;
    this.character.zIndex = 0;
    this.addChild(this.character);

    for (const texture of [...bodyTextures, ...tailTextures]) {
      texture.source.scaleMode = "nearest";
    }

    this.tail = new PIXI.Sprite(tailTextures[0]);
    this.tail.anchor.set(0.5, 90 / SPRITE_HEIGHT);
    this.tail.zIndex = -1;
    this.character.addChild(this.tail);

    this.body = new PIXI.Sprite(bodyTextures[0]);
    this.body.anchor.set(0.5, 90 / SPRITE_HEIGHT);
    this.body.zIndex = 0;
    this.character.addChild(this.body);

    this.facialFeatures.sortableChildren = true;
    this.facialFeatures.zIndex = 2;
    this.character.addChild(this.facialFeatures);

    this.shadow.zIndex = -2;
    this.drawShadow(0);
    this.addChild(this.shadow);

    this.drawEye(this.leftEye, this.leftPupil);
    this.drawEye(this.rightEye, this.rightPupil);
    this.leftEye.position.set(-10, -24);
    this.rightEye.position.set(13, -24);
    this.leftEye.zIndex = 2;
    this.rightEye.zIndex = 2;
    this.facialFeatures.addChild(this.leftEye, this.rightEye);

    this.drawClosedEyes();
    this.closedEyes.visible = false;
    this.closedEyes.zIndex = 3;
    this.facialFeatures.addChild(this.closedEyes);

    this.expressionEyes.zIndex = 3;
    this.facialFeatures.addChild(this.expressionEyes);

    this.leftBrow.zIndex = 4;
    this.rightBrow.zIndex = 4;
    this.facialFeatures.addChild(this.leftBrow, this.rightBrow);
    this.drawBrows();

    rect(this.cheeks, -20, -17, 6, 2, BLUSH, 0.55);
    rect(this.cheeks, 16, -17, 6, 2, BLUSH, 0.55);
    this.cheeks.alpha = 0.3;
    this.cheeks.zIndex = 3;
    this.facialFeatures.addChild(this.cheeks);

    this.mouth.zIndex = 4;
    this.facialFeatures.addChild(this.mouth);
    this.drawMouth();

    rect(this.sparkle, 41, -48, 2, 8, LEMON);
    rect(this.sparkle, 38, -45, 8, 2, LEMON);
    rect(this.sparkle, 48, -36, 1, 5, CORAL);
    rect(this.sparkle, 46, -34, 5, 1, CORAL);
    this.sparkle.visible = false;
    this.sparkle.zIndex = 5;
    this.facialFeatures.addChild(this.sparkle);

    window.addEventListener("pointermove", this.onPointerMove, {
      passive: true,
    });
    window.addEventListener("blur", this.onPointerReset);
  }

  private drawEye(eye: PIXI.Container, pupil: PIXI.Graphics) {
    const eyeSocket = new PIXI.Graphics();
    const pupilMask = new PIXI.Graphics();
    poly(
      eyeSocket,
      [-5, -5, -4, -7, 3, -7, 5, -5, 5, 4, 3, 6, -3, 6, -5, 4],
      0xfffbef,
    );
    poly(
      pupilMask,
      [-5, -5, -4, -7, 3, -7, 5, -5, 5, 4, 3, 6, -3, 6, -5, 4],
      0xffffff,
    );

    poly(
      pupil,
      [-3, -4, -2, -5, 2, -5, 3, -4, 3, 5, 2, 6, -2, 6, -3, 5],
      IRIS_DARK,
    );
    rect(pupil, -2, -3, 4, 8, IRIS_MID);
    rect(pupil, -1, 1, 3, 4, IRIS_LIGHT);
    rect(pupil, -1, -1, 2, 5, FACE_INK);
    rect(pupil, -1, -3, 2, 2, 0xffffff);
    rect(pupil, 2, 1, 1, 1, 0xffffff);
    pupil.mask = pupilMask;
    eye.addChild(eyeSocket, pupil, pupilMask);
  }

  private drawClosedEyes() {
    for (const centerX of [-10, 13]) {
      poly(
        this.closedEyes,
        [
          centerX - 7,
          -29,
          centerX - 5,
          -31,
          centerX + 4,
          -31,
          centerX + 7,
          -28,
          centerX + 7,
          -19,
          centerX + 4,
          -17,
          centerX - 5,
          -17,
          centerX - 7,
          -20,
        ],
        FACE_SKIN,
      );
      rect(this.closedEyes, centerX - 5, -24, 3, 1, FACE_INK);
      rect(this.closedEyes, centerX - 2, -23, 5, 1, FACE_INK);
      rect(this.closedEyes, centerX + 3, -24, 3, 1, FACE_INK);
    }
  }

  private drawBrows() {
    this.leftBrow.clear();
    this.rightBrow.clear();

    if (this.expression === "sad") {
      rect(this.leftBrow, -16, -35, 4, 1, FACE_INK);
      rect(this.leftBrow, -12, -36, 6, 1, FACE_INK);
      rect(this.rightBrow, 7, -36, 6, 1, FACE_INK);
      rect(this.rightBrow, 13, -35, 4, 1, FACE_INK);
      return;
    }

    if (this.expression === "bitter") {
      rect(this.leftBrow, -18, -34, 5, 1, FACE_INK);
      rect(this.leftBrow, -13, -36, 5, 1, FACE_INK);
      rect(this.leftBrow, -8, -38, 3, 1, FACE_INK);
      rect(this.rightBrow, 6, -38, 3, 1, FACE_INK);
      rect(this.rightBrow, 9, -36, 5, 1, FACE_INK);
      rect(this.rightBrow, 14, -34, 5, 1, FACE_INK);
      return;
    }

    if (this.expression === "skeptical") {
      rect(this.leftBrow, -16, -37, 4, 1, FACE_INK);
      rect(this.leftBrow, -12, -36, 6, 1, FACE_INK);
      rect(this.rightBrow, 8, -34, 6, 1, FACE_INK);
      rect(this.rightBrow, 14, -35, 4, 1, FACE_INK);
      return;
    }

    if (this.expression === "smug") {
      rect(this.leftBrow, -16, -37, 8, 1, FACE_INK);
      rect(this.rightBrow, 9, -35, 5, 1, FACE_INK);
      rect(this.rightBrow, 14, -36, 4, 1, FACE_INK);
      return;
    }

    if (this.expression === "thinking") {
      rect(this.leftBrow, -16, -36, 7, 1, FACE_INK);
      rect(this.rightBrow, 8, -37, 9, 1, FACE_INK);
      return;
    }

    if (this.expression === "curious") {
      rect(this.leftBrow, -15, -34, 8, 1, FACE_INK);
      rect(this.rightBrow, 9, -39, 4, 1, FACE_INK);
      rect(this.rightBrow, 13, -38, 4, 1, FACE_INK);
      return;
    }

    if (this.expression === "success") {
      rect(this.leftBrow, -16, -38, 4, 1, FACE_INK);
      rect(this.leftBrow, -12, -37, 6, 1, FACE_INK);
      rect(this.rightBrow, 8, -37, 6, 1, FACE_INK);
      rect(this.rightBrow, 14, -38, 4, 1, FACE_INK);
      return;
    }

    const leftY = this.expression === "excited" ? -37 : -35;
    const rightY = this.expression === "excited" ? -37 : -35;
    rect(this.leftBrow, -15, leftY, 8, 1, FACE_INK);
    rect(this.rightBrow, 9, rightY, 8, 1, FACE_INK);
  }

  private drawExpressionEyes() {
    this.expressionEyes.clear();
    this.leftEye.scale.set(1);
    this.rightEye.scale.set(1);
    this.leftPupil.scale.set(1);
    this.rightPupil.scale.set(1);
    this.leftPupil.visible = true;
    this.rightPupil.visible = true;
    this.leftEye.position.set(-10, -24);
    this.rightEye.position.set(13, -24);

    if (this.expression === "happy") {
      this.leftEye.scale.set(1, 0.84);
      this.rightEye.scale.set(1, 0.84);
      this.leftEye.position.set(-10, -23);
      this.rightEye.position.set(13, -23);
      return;
    }

    if (this.expression === "excited") {
      this.leftEye.scale.set(1.08);
      this.rightEye.scale.set(1.08);
      this.leftPupil.scale.set(1.08);
      this.rightPupil.scale.set(1.08);
      return;
    }

    if (this.expression === "success") {
      this.leftEye.scale.set(0.98, 0.92);
      this.rightEye.scale.set(0.98, 0.92);
      this.leftPupil.scale.set(0.9);
      this.rightPupil.scale.set(0.9);
      this.leftEye.position.set(-10, -23);
      this.rightEye.position.set(13, -23);
      return;
    }

    if (this.expression === "skeptical" || this.expression === "smug") {
      this.leftEye.scale.set(0.82, 0.62);
      this.leftEye.position.set(-10, -23);
      this.rightEye.scale.set(1.04, 1);
      rect(this.expressionEyes, -17, -31, 14, 3, FACE_SKIN);
      rect(this.expressionEyes, -16, -28, 12, 1, FACE_INK);
    }

    if (this.expression === "bitter") {
      this.leftEye.scale.set(1, 0.72);
      this.rightEye.scale.set(1, 0.72);
      this.leftEye.position.set(-10, -23);
      this.rightEye.position.set(13, -23);
      rect(this.expressionEyes, -16, -18, 3, 1, IRIS_LIGHT, 0.8);
      rect(this.expressionEyes, 17, -18, 3, 1, IRIS_LIGHT, 0.8);
    }

    if (this.expression === "surprised") {
      this.leftEye.scale.set(1.08);
      this.rightEye.scale.set(1.08);
      this.leftPupil.scale.set(0.78);
      this.rightPupil.scale.set(0.78);
    }
  }

  private drawMouth() {
    this.mouth.clear();
    if (this.mouthRatio < 0.18) {
      if (this.expression === "happy") {
        rect(this.mouth, -4, -16, 2, 1, FACE_INK);
        rect(this.mouth, -2, -15, 8, 1, FACE_INK);
        rect(this.mouth, 6, -16, 2, 1, FACE_INK);
        rect(this.mouth, -1, -14, 6, 1, CORAL);
        return;
      }
      if (this.expression === "excited") {
        rect(this.mouth, -5, -16, 2, 1, FACE_INK);
        rect(this.mouth, -3, -15, 11, 1, FACE_INK);
        rect(this.mouth, 8, -16, 2, 1, FACE_INK);
        rect(this.mouth, -2, -14, 9, 2, CORAL);
        rect(this.mouth, 0, -12, 5, 1, 0xffb6b0);
        return;
      }
      if (this.expression === "success") {
        rect(this.mouth, -3, -15, 2, 1, FACE_INK);
        rect(this.mouth, -1, -14, 6, 1, FACE_INK);
        rect(this.mouth, 5, -15, 2, 1, FACE_INK);
        rect(this.mouth, 0, -13, 4, 1, CORAL);
        return;
      }
      if (this.expression === "bitter") {
        rect(this.mouth, -5, -14, 3, 1, FACE_INK);
        rect(this.mouth, -2, -15, 3, 1, FACE_INK);
        rect(this.mouth, 1, -14, 3, 1, FACE_INK);
        rect(this.mouth, 4, -15, 3, 1, FACE_INK);
        rect(this.mouth, 7, -14, 2, 1, FACE_INK);
        return;
      }
      if (this.expression === "sad") {
        rect(this.mouth, -3, -13, 2, 1, FACE_INK);
        rect(this.mouth, -1, -15, 6, 1, FACE_INK);
        rect(this.mouth, 5, -13, 2, 1, FACE_INK);
        return;
      }
      if (this.expression === "skeptical") {
        rect(this.mouth, -2, -14, 5, 1, FACE_INK);
        rect(this.mouth, 3, -15, 3, 1, FACE_INK);
        return;
      }
      if (this.expression === "smug") {
        rect(this.mouth, -5, -16, 2, 1, FACE_INK);
        rect(this.mouth, -3, -15, 11, 1, FACE_INK);
        rect(this.mouth, 8, -16, 2, 1, FACE_INK);
        rect(this.mouth, -2, -14, 9, 2, CORAL);
        rect(this.mouth, 0, -12, 5, 1, 0xffb6b0);
        return;
      }
      if (this.expression === "surprised") {
        rect(this.mouth, 0, -16, 4, 4, FACE_INK);
        rect(this.mouth, 1, -15, 2, 2, CORAL);
        return;
      }
      if (this.expression === "thinking") {
        rect(this.mouth, 1, -14, 5, 1, FACE_INK);
        rect(this.mouth, 5, -15, 2, 1, FACE_INK);
        return;
      }
      if (this.expression === "curious") {
        rect(this.mouth, 0, -15, 4, 3, FACE_INK);
        rect(this.mouth, 1, -14, 2, 1, CORAL);
        return;
      }
      rect(this.mouth, -2, -15, 1, 1, FACE_INK);
      rect(this.mouth, -1, -14, 6, 1, FACE_INK);
      rect(this.mouth, 5, -15, 1, 1, FACE_INK);
      return;
    }

    const large = this.mouthRatio > 0.7;
    const halfWidth = large ? 4 : 3;
    const centerX = 2;
    const top = large ? -16 : -15;
    const height = large ? 5 : 4;
    poly(
      this.mouth,
      [
        centerX - halfWidth,
        top,
        centerX - halfWidth + 1,
        top - 1,
        centerX + halfWidth - 1,
        top - 1,
        centerX + halfWidth,
        top,
        centerX + halfWidth - 1,
        top + height - 1,
        centerX - halfWidth + 1,
        top + height - 1,
      ],
      FACE_INK,
    );
    rect(
      this.mouth,
      centerX - halfWidth + 1,
      top + 1,
      halfWidth * 2 - 2,
      height - 2,
      CORAL,
    );
    if (large) {
      rect(this.mouth, centerX - 2, top + height - 2, 4, 1, 0xffb6b0);
    }
  }

  private drawShadow(inset: number) {
    this.shadow.clear();
    rect(this.shadow, -31 + inset, 86, 62 - inset * 2, 3, FACE_INK, 0.2);
    rect(this.shadow, -21 + inset, 89, 42 - inset * 2, 1, FACE_INK, 0.12);
  }

  private readonly onPointerMove = (event: PointerEvent) => {
    const bounds = this.canvas.getBoundingClientRect();
    this.pointerX = Math.max(
      -1,
      Math.min(1, (event.clientX - (bounds.left + bounds.width / 2)) / 160),
    );
    this.pointerY = Math.max(
      -1,
      Math.min(1, (event.clientY - (bounds.top + bounds.height / 2)) / 130),
    );
  };

  private readonly onPointerReset = () => {
    this.pointerX = 0;
    this.pointerY = 0;
  };

  private getBaseRotation() {
    const presentationRotation = this.presentation === "peek-left" ? 0.16 : 0;
    const expressionRotation = this.expression === "curious" ? -0.04 : 0;
    return presentationRotation + expressionRotation;
  }

  update(now: number) {
    const bodySequenceFrame =
      this.reducedMotion || this.presentation === "peek-left"
        ? 0
        : Math.floor(now / BODY_FRAME_DURATION_MS) % BODY_FRAME_SEQUENCE.length;
    const bodyFrame = BODY_FRAME_SEQUENCE[bodySequenceFrame];
    if (bodyFrame !== this.lastBodyFrame) {
      this.body.texture = this.bodyTextures[bodyFrame];
      this.facialFeatures.y = -BODY_FRAME_LIFTS[bodyFrame];
      this.drawShadow(BODY_FRAME_LIFTS[bodyFrame]);
      this.lastBodyFrame = bodyFrame;
    }

    const tailSequenceFrame =
      this.reducedMotion || this.presentation === "peek-left"
        ? 0
        : Math.floor(now / TAIL_FRAME_DURATION_MS) % TAIL_FRAME_SEQUENCE.length;
    const tailFrame = TAIL_FRAME_SEQUENCE[tailSequenceFrame];
    if (tailFrame !== this.lastTailFrame) {
      this.tail.texture = this.tailTextures[tailFrame];
      this.lastTailFrame = tailFrame;
    }

    if (!this.reducedMotion && now >= this.nextBlinkAt) {
      this.blinkUntil = now + 145;
      this.nextBlinkAt = now + 2200 + Math.random() * 3000;
    }

    const blinking = now < this.blinkUntil;
    this.leftEye.visible = !blinking;
    this.rightEye.visible = !blinking;
    this.expressionEyes.visible = !blinking;
    this.closedEyes.visible = blinking;

    const tracking = this.reducedMotion ? 0 : 1;
    const expressionGazeX = this.expression === "curious" ? 1 : 0;
    const expressionGazeY = this.expression === "success" ? -0.7 : 0;
    this.pupilX +=
      (this.pointerX * 2 * tracking + expressionGazeX - this.pupilX) * 0.4;
    this.pupilY +=
      (this.pointerY * 1.5 * tracking + expressionGazeY - this.pupilY) * 0.4;
    const pupilX = Math.max(-2, Math.min(2, Math.round(this.pupilX)));
    const pupilY = Math.max(-1, Math.min(1, Math.round(this.pupilY)));
    this.leftPupil.position.set(pupilX, pupilY);
    this.rightPupil.position.set(pupilX, pupilY);

    const baseRotation = this.getBaseRotation();
    if (!this.reducedMotion && this.expression === "smug") {
      const phase = (now - this.expressionStartedAt) / 130;
      this.character.rotation = baseRotation + Math.sin(phase) * 0.012;
      this.character.y = Math.round(Math.sin(phase * 0.5));
    } else {
      this.character.rotation = baseRotation;
      this.character.y = 0;
    }
  }

  setMouthOpen(ratio: number) {
    const next = Math.max(0, Math.min(1, ratio));
    if (Math.abs(next - this.mouthRatio) < 0.12) return;
    this.mouthRatio = next;
    this.drawMouth();
  }

  setExpression(expression: PixelExpression) {
    if (this.expression === expression) return;
    this.expression = expression;
    this.expressionStartedAt = performance.now();
    this.cheeks.alpha =
      expression === "excited"
        ? 1
        : expression === "success"
          ? 0.8
          : expression === "happy"
            ? 0.72
            : expression === "smug"
              ? 0.72
              : 0.3;
    this.sparkle.visible = expression === "excited";
    this.character.rotation = this.getBaseRotation();
    this.drawBrows();
    this.drawExpressionEyes();
    this.drawMouth();

    this.leftEye.visible = true;
    this.rightEye.visible = true;
    this.expressionEyes.visible = true;
    this.closedEyes.visible = false;
  }

  setReducedMotion(reduced: boolean) {
    this.reducedMotion = reduced;
  }

  setPresentation(presentation: AvatarPresentation) {
    this.presentation = presentation;
    const peeking = presentation === "peek-left";
    this.tail.visible = !peeking;
    this.shadow.visible = !peeking;
    this.character.rotation = this.getBaseRotation();
    if (peeking) {
      this.body.texture = this.bodyTextures[0];
      this.facialFeatures.y = 0;
      this.lastBodyFrame = 0;
    }
  }

  dispose() {
    window.removeEventListener("pointermove", this.onPointerMove);
    window.removeEventListener("blur", this.onPointerReset);
    for (const texture of [...this.bodyTextures, ...this.tailTextures]) {
      texture.destroy(true);
    }
  }
}

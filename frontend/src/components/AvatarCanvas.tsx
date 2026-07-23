import * as PIXI from "pixi.js";
import { useEffect, useRef } from "react";

type AvatarCanvasProps = {
  speaking?: boolean;
};

export function AvatarCanvas({ speaking = false }: AvatarCanvasProps) {
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    let cancelled = false;
    let app: PIXI.Application | null = null;
    let pointerX = 0;
    let pointerY = 0;

    const onPointerMove = (event: PointerEvent) => {
      const bounds = container.getBoundingClientRect();
      pointerX =
        ((event.clientX - bounds.left) / Math.max(bounds.width, 1) - 0.5) * 2;
      pointerY =
        ((event.clientY - bounds.top) / Math.max(bounds.height, 1) - 0.5) * 2;
    };
    container.addEventListener("pointermove", onPointerMove);

    const setup = async () => {
      const nextApp = new PIXI.Application();
      await nextApp.init({
        resizeTo: container,
        backgroundAlpha: 0,
        antialias: true,
        resolution: Math.min(window.devicePixelRatio, 2),
      });
      if (cancelled) {
        nextApp.destroy(true);
        return;
      }

      app = nextApp;
      container.appendChild(nextApp.canvas);

      const avatar = new PIXI.Container();
      avatar.position.set(0, 8);
      nextApp.stage.addChild(avatar);

      const body = new PIXI.Graphics();
      body.ellipse(0, 55, 122, 166).fill({ color: 0x1b6680, alpha: 0.96 });
      body.ellipse(0, 55, 108, 152).fill({ color: 0x298ba5, alpha: 0.8 });
      body.position.set(0, 12);
      avatar.addChild(body);

      const dress = new PIXI.Graphics();
      dress.roundRect(-88, 82, 176, 120, 42).fill({ color: 0xf3f6f3 });
      dress
        .roundRect(-74, 98, 148, 92, 28)
        .fill({ color: 0x9cc4c6, alpha: 0.48 });
      avatar.addChild(dress);

      const tail = new PIXI.Graphics();
      tail
        .moveTo(-94, 116)
        .quadraticCurveTo(-170, 76, -172, 4)
        .quadraticCurveTo(-138, 36, -92, 72)
        .fill({ color: 0x2a91a9 });
      tail.position.set(0, 42);
      avatar.addChild(tail);

      const hair = new PIXI.Graphics();
      hair
        .moveTo(-84, 12)
        .quadraticCurveTo(-54, -80, 0, -84)
        .quadraticCurveTo(58, -80, 84, 12)
        .lineTo(56, 78)
        .lineTo(-56, 78)
        .closePath()
        .fill({ color: 0x173a50 });
      avatar.addChild(hair);

      const face = new PIXI.Graphics();
      face.circle(0, 2, 64).fill({ color: 0xf5d3b7 });
      avatar.addChild(face);

      const leftEye = new PIXI.Graphics();
      leftEye.ellipse(-28, -2, 20, 27).fill({ color: 0xffffff });
      const rightEye = new PIXI.Graphics();
      rightEye.ellipse(28, -2, 20, 27).fill({ color: 0xffffff });
      avatar.addChild(leftEye, rightEye);

      const leftPupil = new PIXI.Graphics();
      leftPupil.circle(-28, 0, 7).fill({ color: 0x102a35 });
      const rightPupil = new PIXI.Graphics();
      rightPupil.circle(28, 0, 7).fill({ color: 0x102a35 });
      avatar.addChild(leftPupil, rightPupil);

      const mouth = new PIXI.Graphics();
      mouth.roundRect(-14, 29, 28, 6, 3).fill({ color: 0x9c4a58 });
      avatar.addChild(mouth);

      const scaleAvatar = () => {
        const scale = Math.min(
          container.clientWidth / 420,
          container.clientHeight / 340,
        );
        avatar.scale.set(Math.max(scale, 0.55));
        avatar.position.set(
          container.clientWidth / 2,
          container.clientHeight / 2 - 10,
        );
      };
      scaleAvatar();

      let nextBlinkAt = performance.now() + 2200;
      let blinkUntil = 0;
      nextApp.ticker.add(() => {
        const now = performance.now();
        scaleAvatar();
        const reducedMotion = window.matchMedia(
          "(prefers-reduced-motion: reduce)",
        ).matches;
        const breath = reducedMotion ? 1 : 1 + Math.sin(now / 2000) * 0.025;
        body.scale.y = breath;
        tail.rotation = reducedMotion ? 0 : Math.sin(now / 850) * 0.08;

        if (now >= nextBlinkAt) {
          blinkUntil = now + 135;
          nextBlinkAt = now + 2000 + Math.random() * 3000;
        }
        const eyeScale = now < blinkUntil ? 0.08 : 1;
        leftEye.scale.y = eyeScale;
        rightEye.scale.y = eyeScale;
        leftPupil.y = pointerY * 3;
        rightPupil.y = pointerY * 3;
        leftPupil.x = -28 + pointerX * 4;
        rightPupil.x = 28 + pointerX * 4;
        mouth.scale.y = speaking ? 1.4 + Math.abs(Math.sin(now / 90)) * 0.6 : 1;
      });
    };

    void setup();
    return () => {
      cancelled = true;
      container.removeEventListener("pointermove", onPointerMove);
      app?.destroy(true, {
        children: true,
        texture: true,
        textureSource: true,
      });
      app = null;
    };
  }, [speaking]);

  return (
    <div
      ref={containerRef}
      className="avatar-canvas"
      role="img"
      aria-label="Animated whale girl avatar"
    />
  );
}

import * as PIXI from "pixi.js";
import "pixi.js/unsafe-eval";
import {
  forwardRef,
  useEffect,
  useImperativeHandle,
  useRef,
  useState,
} from "react";
import { loadPixelTexture } from "./avatar/loadPixelTexture";
import {
  type AvatarPresentation,
  PixelDsChan,
  type PixelExpression,
} from "./avatar/PixelDsChan";

export const AVATAR_RENDER_REVISION = "v14-ds-curious-csp-face";

const fallbackRotation = (
  presentation: AvatarPresentation,
  expression: PixelExpression,
) =>
  (presentation === "peek-left" ? 0.16 : 0) +
  (expression === "curious" ? -0.04 : 0);

export type AvatarHandle = {
  setMouthOpen: (ratio: number) => void;
  setExpression: (expression: PixelExpression) => void;
};

type AvatarCanvasProps = {
  reducedMotion?: boolean;
  className?: string;
  presentation?: AvatarPresentation;
};

export const AvatarCanvas = forwardRef<AvatarHandle, AvatarCanvasProps>(
  function AvatarCanvas(
    { reducedMotion = false, className = "", presentation = "full" },
    forwardedRef,
  ) {
    const containerRef = useRef<HTMLDivElement>(null);
    const fallbackRef = useRef<HTMLDivElement>(null);
    const characterRef = useRef<PixelDsChan | null>(null);
    const reducedMotionRef = useRef(reducedMotion);
    const presentationRef = useRef(presentation);
    const mouthRatioRef = useRef(0);
    const expressionRef = useRef<PixelExpression>("neutral");
    const [fallback, setFallback] = useState(true);
    const [ready, setReady] = useState(false);

    useImperativeHandle(
      forwardedRef,
      () => ({
        setMouthOpen: (ratio) => {
          mouthRatioRef.current = ratio;
          characterRef.current?.setMouthOpen(ratio);
          if (fallbackRef.current) {
            fallbackRef.current.dataset.mouth =
              ratio > 0.7 ? "large" : ratio >= 0.18 ? "small" : "closed";
          }
        },
        setExpression: (expression) => {
          expressionRef.current = expression;
          characterRef.current?.setExpression(expression);
          if (containerRef.current) {
            containerRef.current.dataset.expression = expression;
          }
          if (fallbackRef.current) {
            fallbackRef.current.dataset.expression = expression;
            const rotation = fallbackRotation(
              presentationRef.current,
              expression,
            );
            fallbackRef.current.style.transform = rotation
              ? `rotate(${rotation}rad)`
              : "none";
          }
        },
      }),
      [],
    );

    useEffect(() => {
      reducedMotionRef.current = reducedMotion;
      characterRef.current?.setReducedMotion(reducedMotion);
    }, [reducedMotion]);

    useEffect(() => {
      presentationRef.current = presentation;
      characterRef.current?.setPresentation(presentation);
    }, [presentation]);

    useEffect(() => {
      if (!fallback) return;
      const container = containerRef.current;
      const character = fallbackRef.current;
      if (!container || !character) return;

      const layout = () => {
        const width = container.clientWidth;
        const height = container.clientHeight;
        const peeking = presentation === "peek-left";
        const scale = Math.max(
          peeking ? 2 : 1,
          Math.floor(
            peeking
              ? Math.min(width / 110, height / 105)
              : Math.min(width / 142, height / 188),
          ),
        );
        const anchorX = 68 * scale;
        const anchorY = 90 * scale;
        const positionX = peeking ? scale * 30 : width * 0.5;
        const positionY = peeking ? scale * 90 : height / 2 - scale;
        character.style.width = `${136 * scale}px`;
        character.style.height = `${181 * scale}px`;
        character.style.left = `${Math.round(positionX - anchorX)}px`;
        character.style.top = `${Math.round(positionY - anchorY)}px`;
        character.style.transformOrigin = `${anchorX}px ${anchorY}px`;
        const rotation = fallbackRotation(
          presentationRef.current,
          expressionRef.current,
        );
        character.style.transform = rotation
          ? `rotate(${rotation}rad)`
          : "none";
      };
      const trackPointer = (event: PointerEvent) => {
        if (reducedMotion) return;
        const bounds = container.getBoundingClientRect();
        const scale = character.clientWidth / 136;
        const offsetX = Math.max(
          -2,
          Math.min(2, (event.clientX - (bounds.left + bounds.width / 2)) / 80),
        );
        const offsetY = Math.max(
          -1.5,
          Math.min(
            1.5,
            (event.clientY - (bounds.top + bounds.height / 2)) / 85,
          ),
        );
        character.style.setProperty(
          "--fallback-pupil-x",
          `${Math.round(offsetX * scale)}px`,
        );
        character.style.setProperty(
          "--fallback-pupil-y",
          `${Math.round(offsetY * scale)}px`,
        );
      };
      const resetPointer = () => {
        character.style.setProperty("--fallback-pupil-x", "0px");
        character.style.setProperty("--fallback-pupil-y", "0px");
      };

      layout();
      const observer = new ResizeObserver(layout);
      observer.observe(container);
      window.addEventListener("pointermove", trackPointer, { passive: true });
      window.addEventListener("blur", resetPointer);
      return () => {
        observer.disconnect();
        window.removeEventListener("pointermove", trackPointer);
        window.removeEventListener("blur", resetPointer);
      };
    }, [fallback, presentation, reducedMotion]);

    useEffect(() => {
      const container = containerRef.current;
      if (!container) return;

      let cancelled = false;
      let app: PIXI.Application | null = null;
      let appInitialized = false;
      let character: PixelDsChan | null = null;
      setReady(false);

      const setup = async () => {
        const nextApp = new PIXI.Application();
        app = nextApp;
        await nextApp.init({
          resizeTo: container,
          backgroundAlpha: 0,
          antialias: false,
          autoDensity: true,
          resolution: Math.min(window.devicePixelRatio, 2),
          roundPixels: true,
          preference: ["webgl", "canvas"],
        });
        appInitialized = true;
        if (cancelled) {
          nextApp.destroy(true);
          return;
        }

        container.appendChild(nextApp.canvas);
        const [bodyTextures, tailTextures] = await Promise.all([
          Promise.all(
            [0, 1, 2].map((frame) =>
              loadPixelTexture(
                `/sprites/ds-chan-v4-body-${frame}.png?rev=${AVATAR_RENDER_REVISION}`,
              ),
            ),
          ),
          Promise.all(
            Array.from({ length: 13 }, (_, frame) =>
              loadPixelTexture(
                `/sprites/ds-chan-v5-tail-${frame}.png?rev=${AVATAR_RENDER_REVISION}`,
              ),
            ),
          ),
        ]);
        if (cancelled) {
          for (const texture of [...bodyTextures, ...tailTextures]) {
            texture.destroy(true);
          }
          nextApp.destroy(true);
          return;
        }

        const nextCharacter = new PixelDsChan(
          nextApp.canvas,
          bodyTextures,
          tailTextures,
        );
        nextCharacter.setReducedMotion(reducedMotionRef.current);
        nextCharacter.setPresentation(presentationRef.current);
        nextCharacter.setMouthOpen(mouthRatioRef.current);
        nextCharacter.setExpression(expressionRef.current);
        character = nextCharacter;
        characterRef.current = nextCharacter;
        nextApp.stage.addChild(nextCharacter);

        const layout = () => {
          const width = container.clientWidth;
          const height = container.clientHeight;
          const peeking = presentationRef.current === "peek-left";
          const scale = Math.max(
            peeking ? 2 : 1,
            Math.floor(
              peeking
                ? Math.min(width / 110, height / 105)
                : Math.min(width / 142, height / 188),
            ),
          );
          nextCharacter.scale.set(scale);
          nextCharacter.position.set(
            peeking ? Math.round(scale * 30) : Math.round(width * 0.5),
            peeking ? Math.round(scale * 90) : Math.round(height / 2 - scale),
          );
        };
        layout();
        nextApp.ticker.add(() => {
          layout();
          nextCharacter.update(performance.now());
        });
        setFallback(false);
        setReady(true);
      };

      void setup().catch((error: unknown) => {
        if (cancelled) return;
        console.error("Avatar renderer failed; using DOM fallback.", error);
        if (app && appInitialized) {
          app.destroy(true, {
            children: true,
            texture: false,
            textureSource: false,
          });
        }
        app = null;
        for (const canvas of container.querySelectorAll("canvas")) {
          canvas.remove();
        }
        setFallback(true);
        setReady(true);
      });
      return () => {
        cancelled = true;
        setReady(false);
        character?.dispose();
        characterRef.current = null;
        if (app && appInitialized) {
          app.destroy(true, {
            children: true,
            texture: false,
            textureSource: false,
          });
        }
        app = null;
      };
    }, []);

    return (
      <div
        ref={containerRef}
        className={`avatar-canvas ${className}`}
        role="img"
        aria-label={
          presentation === "peek-left"
            ? "身体在左侧、向右探头并带有差分表情的像素 DS酱"
            : "会眨眼、看向指针并带有差分表情的像素 DS酱"
        }
        data-presentation={presentation}
        data-avatar-ready={ready ? "true" : "false"}
        data-avatar-renderer={fallback ? "dom" : "pixi"}
        data-expression="neutral"
      >
        {fallback ? (
          <div
            ref={fallbackRef}
            className="avatar-fallback"
            data-expression="neutral"
            data-mouth="closed"
            data-presentation={presentation}
            data-reduced-motion={reducedMotion ? "true" : "false"}
            aria-hidden="true"
          >
            <span className="avatar-fallback-shadow" />
            {presentation === "full" ? (
              <img
                className="avatar-fallback-tail"
                src={`/sprites/ds-chan-v5-tail-0.png?rev=${AVATAR_RENDER_REVISION}`}
                alt=""
              />
            ) : null}
            <img
              className="avatar-fallback-body"
              src={`/sprites/ds-chan-v4-body-0.png?rev=${AVATAR_RENDER_REVISION}`}
              alt=""
            />
            <span className="avatar-fallback-eye avatar-fallback-eye-left">
              <i />
            </span>
            <span className="avatar-fallback-eye avatar-fallback-eye-right">
              <i />
            </span>
            <span className="avatar-fallback-mouth" />
            <span className="avatar-fallback-sparkle" />
            <span className="avatar-fallback-cheek avatar-fallback-cheek-left" />
            <span className="avatar-fallback-cheek avatar-fallback-cheek-right" />
          </div>
        ) : null}
      </div>
    );
  },
);

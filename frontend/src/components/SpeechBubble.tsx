import { useEffect, useLayoutEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

type SpeechBubbleProps = {
  text: string;
  thinking?: boolean;
  expanded?: boolean;
  pointerDirection?: "bottom-left" | "left" | "top-left";
};

export function SpeechBubble({
  text,
  thinking = false,
  expanded = false,
  pointerDirection = expanded ? "left" : "bottom-left",
}: SpeechBubbleProps) {
  const hostRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const copyRef = useRef<HTMLDivElement>(null);
  const [height, setHeight] = useState(expanded ? 112 : 96);
  const contentVersion = `${text.length}:${thinking ? 1 : 0}`;

  useLayoutEffect(() => {
    void contentVersion;
    const copy = copyRef.current;
    if (!copy) return;

    let frame = 0;
    const measure = () => {
      window.cancelAnimationFrame(frame);
      frame = window.requestAnimationFrame(() => {
        const compact = window.innerWidth <= 980;
        const minimum = expanded ? 112 : 96;
        const maximum = compact
          ? expanded
            ? 320
            : 220
          : expanded
            ? Math.min(430, Math.max(260, window.innerHeight - 300))
            : Math.min(250, Math.max(150, window.innerHeight - 450));
        const bubbleChrome = expanded ? 48 : 52;
        setHeight(
          Math.min(
            maximum,
            Math.max(minimum, copy.scrollHeight + bubbleChrome),
          ),
        );
        if (thinking) copy.scrollTop = copy.scrollHeight;
      });
    };

    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(copy);
    window.addEventListener("resize", measure);
    return () => {
      window.cancelAnimationFrame(frame);
      observer.disconnect();
      window.removeEventListener("resize", measure);
    };
  }, [contentVersion, expanded, thinking]);

  useEffect(() => {
    const host = hostRef.current;
    const canvas = canvasRef.current;
    if (!host || !canvas) return;

    const draw = () => {
      const bounds = host.getBoundingClientRect();
      const ratio = Math.min(window.devicePixelRatio, 2);
      canvas.width = Math.max(1, Math.round(bounds.width * ratio));
      canvas.height = Math.max(1, Math.round(bounds.height * ratio));
      const context = canvas.getContext("2d");
      if (!context) return;
      context.setTransform(ratio, 0, 0, ratio, 0, 0);
      context.clearRect(0, 0, bounds.width, bounds.height);
      context.imageSmoothingEnabled = false;

      const width = bounds.width;
      const height = bounds.height;
      context.fillStyle = "#fff9e9";
      context.strokeStyle = "#ef5b5f";
      context.lineWidth = 3;
      context.beginPath();

      if (pointerDirection === "left" || pointerDirection === "top-left") {
        const bodyLeft = 28;
        const pointerY =
          pointerDirection === "top-left"
            ? Math.min(height - 34, 42)
            : Math.min(height - 52, 205);
        context.moveTo(bodyLeft, 4);
        context.lineTo(width - 4, 4);
        context.lineTo(width - 4, height - 4);
        context.lineTo(bodyLeft, height - 4);
        context.lineTo(bodyLeft, pointerY + 24);
        context.lineTo(4, pointerY);
        context.lineTo(bodyLeft, pointerY - 24);
        context.closePath();
        context.fill();
        context.stroke();
        return;
      }

      const tailTip = Math.min(32, width * 0.07);
      const tailBaseNear = tailTip + 28;
      const tailBaseFar = tailTip + 58;
      context.moveTo(4, 4);
      context.lineTo(width - 4, 4);
      context.lineTo(width - 4, height - 23);
      context.lineTo(tailBaseFar, height - 23);
      context.lineTo(tailTip, height - 4);
      context.lineTo(tailBaseNear, height - 23);
      context.lineTo(4, height - 23);
      context.closePath();
      context.fill();
      context.stroke();
    };

    draw();
    const observer = new ResizeObserver(draw);
    observer.observe(host);
    return () => observer.disconnect();
  }, [pointerDirection]);

  return (
    <div
      ref={hostRef}
      className={expanded ? "comic-bubble expanded" : "comic-bubble"}
      style={{ height }}
      data-pointer-direction={pointerDirection}
    >
      <canvas ref={canvasRef} />
      <div ref={copyRef} className="bubble-copy" aria-live="polite">
        {thinking && !text ? (
          <p>正在整理线索</p>
        ) : (
          <ReactMarkdown
            remarkPlugins={[remarkGfm]}
            components={{
              a: ({ children, ...props }) => (
                <a {...props} target="_blank" rel="noreferrer">
                  {children}
                </a>
              ),
            }}
          >
            {text}
          </ReactMarkdown>
        )}
        {thinking && <span className="typing-dots">...</span>}
      </div>
    </div>
  );
}

import * as PIXI from "pixi.js";

export function clearPartialAlpha(data: Uint8ClampedArray) {
  for (let alphaIndex = 3; alphaIndex < data.length; alphaIndex += 4) {
    const alpha = data[alphaIndex];
    if (alpha !== 0 && alpha !== 255) data[alphaIndex] = 0;
  }
}

export async function loadPixelTexture(url: string) {
  const image = new Image();
  image.decoding = "async";
  image.src = url;
  await image.decode();

  const canvas = document.createElement("canvas");
  canvas.width = image.naturalWidth;
  canvas.height = image.naturalHeight;
  const context = canvas.getContext("2d", { willReadFrequently: true });
  if (!context) throw new Error("Unable to prepare the pixel texture.");

  context.imageSmoothingEnabled = false;
  context.drawImage(image, 0, 0);
  const imageData = context.getImageData(0, 0, canvas.width, canvas.height);
  clearPartialAlpha(imageData.data);
  context.putImageData(imageData, 0, 0);

  const texture = PIXI.Texture.from(canvas);
  texture.source.scaleMode = "nearest";
  return texture;
}

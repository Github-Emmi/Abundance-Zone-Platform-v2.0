class AIOrbAnimation {
  constructor() {
    this.started = false;
  }

  start() {
    if (this.started || typeof window.p5 === 'undefined') return;
    this.started = true;
    const canvas = document.getElementById('p5-ai-float-canvas');
    if (!canvas) return;

    new window.p5((p) => {
      p.setup = () => {
        const size = window.innerWidth < 640 ? 56 : 64;
        const renderer = p.createCanvas(size, size);
        renderer.parent(canvas);
        p.pixelDensity(1);
      };
      p.draw = () => {
        p.clear();
        p.noStroke();
        p.push();
        p.translate(p.width / 2, p.height / 2);
        p.rotate(p.frameCount * 0.012);
        for (let i = 0; i < 3; i += 1) {
          p.fill(139 - i * 18, 92 + i * 24, 246, 115 - i * 20);
          p.ellipse(p.cos(p.frameCount * 0.018 + i * 2) * (7 + i * 3), p.sin(p.frameCount * 0.02 + i * 2) * (5 + i * 2), 25 + i * 5, 25 + i * 5);
        }
        p.pop();
      };
    }, canvas.parentNode);
  }
}

const aiOrbAnimation = new AIOrbAnimation();
document.addEventListener('DOMContentLoaded', () => aiOrbAnimation.start());

document.addEventListener('aiConversationCreated', event => {
  const id = event.detail?.id;
  const input = document.getElementById('ai-floating-conversation-id');
  if (input && id) input.value = id;
});

document.addEventListener('aiConversationLoaded', event => {
  const id = event.detail?.id;
  const input = document.getElementById('ai-floating-conversation-id');
  if (input && id) input.value = id;
  const messages = document.getElementById('ai-floating-messages');
  if (messages) messages.scrollTop = messages.scrollHeight;
});

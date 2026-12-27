class GlassToastController {
  mount() {
    document.querySelectorAll('[data-glass-toast]').forEach((toast, index) => {
      if (toast.dataset.ready) return;
      toast.dataset.ready = 'true';
      const orb = toast.querySelector('[data-toast-orb]');
      if (orb && window.p5) {
        const color = toast.classList.contains('is-error') ? [244, 63, 94] : toast.classList.contains('is-success') ? [16, 185, 129] : [59, 130, 246];
        new window.p5(p => {
          p.setup = () => { const renderer = p.createCanvas(28, 28); renderer.parent(orb); p.pixelDensity(1); };
          p.draw = () => {
            p.clear(); p.noStroke();
            const pulse = 5 + Math.sin(p.frameCount * .09 + index) * 2;
            p.fill(...color, 65); p.circle(14, 14, pulse * 2);
            p.fill(...color, 155); p.circle(14, 14, pulse);
          };
        }, orb);
      }
      window.setTimeout(() => this.dismiss(toast), 8500);
    });
  }

  dismiss(toast) {
    if (!toast || toast.dataset.dismissed) return;
    toast.dataset.dismissed = 'true';
    toast.classList.add('is-leaving');
    window.setTimeout(() => toast.remove(), 220);
  }
}

const adminGlassToastController = new GlassToastController();
document.addEventListener('DOMContentLoaded', () => adminGlassToastController.mount());
document.addEventListener('click', event => {
  if (event.target.closest('[data-toast-close]')) adminGlassToastController.dismiss(event.target.closest('[data-glass-toast]'));
});
document.body.addEventListener('htmx:afterSwap', () => adminGlassToastController.mount());

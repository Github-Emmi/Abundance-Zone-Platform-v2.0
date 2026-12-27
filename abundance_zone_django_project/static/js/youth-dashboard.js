class YouthActionGlassModal {
  constructor() {
    this.modal = document.getElementById('youth-action-modal');
    this.backdrop = document.getElementById('youth-action-backdrop');
    this.trigger = null;
    if (!this.modal || !this.backdrop) return;
    document.addEventListener('click', event => this.handleClick(event));
    document.addEventListener('keydown', event => this.handleKeydown(event));
    document.body.addEventListener('htmx:afterSwap', event => {
      if (event.target.id === 'youth-results' || event.target.id === 'event-results') this.close();
    });
  }

  handleClick(event) {
    const trigger = event.target.closest('.youth-action-trigger, .event-action-trigger');
    if (trigger) {
      event.preventDefault();
      this.open(trigger);
      return;
    }
    if (event.target.closest('[data-youth-action-dismiss]')) this.close();
  }

  handleKeydown(event) {
    if (event.key === 'Escape' && !this.modal.hidden) this.close();
    if ((event.key === 'Enter' || event.key === ' ') && event.target.matches('.youth-action-trigger, .event-action-trigger')) {
      event.preventDefault();
      this.open(event.target);
    }
  }

  open(trigger) {
    this.trigger = trigger;
    const isEvent = trigger.dataset.recordType === 'event';
    const title = document.getElementById('youth-action-title');
    const description = document.getElementById('youth-action-description');
    const setText = (id, value) => { const element = document.getElementById(id); if (element) element.textContent = value; };
    title.textContent = trigger.dataset.recordName || trigger.dataset.youthName || (isEvent ? 'Event' : 'Youth profile');
    setText('record-action-eyebrow', isEvent ? 'Event record actions' : 'Youth record actions');
    description.textContent = isEvent ? 'Choose an action for this event.' : 'Choose an action for this youth record.';
    setText('record-action-profile-label', isEvent ? 'View event details' : 'View profile');
    setText('record-action-profile-help', isEvent ? 'RSVP and attendance history' : 'Details and history');
    setText('record-action-edit-label', isEvent ? 'Edit event' : 'Edit profile');
    setText('record-action-edit-help', isEvent ? 'Update schedule and audience' : 'Update details and status');
    setText('record-action-admin-label', isEvent ? 'Open Admin record' : 'Open Admin record');
    setText('record-action-admin-help', 'Full Django Admin CRUD');
    document.getElementById('youth-action-profile').href = trigger.dataset.profileUrl;
    document.getElementById('youth-action-edit').href = trigger.dataset.editUrl;
    document.getElementById('youth-action-admin').href = trigger.dataset.adminUrl;
    document.getElementById('youth-action-archive-form').action = trigger.dataset.archiveUrl;
    const extraLink = document.getElementById('record-action-extra');
    if (isEvent && trigger.dataset.extraUrl) {
      extraLink.href = trigger.dataset.extraUrl;
      extraLink.hidden = false;
      setText('record-action-extra-label', trigger.dataset.extraLabel || 'Related action');
      setText('record-action-extra-help', trigger.dataset.extraHelp || 'Open related workflow');
    } else {
      extraLink.hidden = true;
      extraLink.removeAttribute('href');
    }
    setText('record-action-archive-label', isEvent ? 'Cancel event' : 'Archive profile');
    document.getElementById('record-action-archive-confirm').value = isEvent
      ? 'Cancel this event? RSVP and attendance history will be retained.'
      : 'Archive this youth profile? The profile and history will be retained.';

    const results = trigger.closest('[data-action-table]') || document.getElementById('youth-results') || document.getElementById('event-results');
    const bounds = results?.getBoundingClientRect();
    const modalHeight = trigger.dataset.extraUrl ? 340 : 292;
    const modalWidth = Math.min(320, window.innerWidth - 24);
    const topLimit = 12;
    const bottomLimit = window.innerHeight - modalHeight - 16;
    let desiredTop = bounds ? bounds.bottom - modalHeight - 14 : bottomLimit;
    desiredTop = Math.max(topLimit, Math.min(desiredTop, bottomLimit));
    let desiredLeft = bounds ? bounds.left + 14 : 14;
    desiredLeft = Math.max(12, Math.min(desiredLeft, window.innerWidth - modalWidth - 12));

    this.modal.style.top = `${desiredTop}px`;
    this.modal.style.left = `${desiredLeft}px`;
    this.modal.style.width = `${modalWidth}px`;
    this.modal.hidden = false;
    this.backdrop.hidden = false;
    document.body.classList.add('youth-modal-open');
    this.modal.querySelector('[data-youth-action-dismiss]')?.focus();
  }

  close() {
    if (this.modal.hidden) return;
    this.modal.hidden = true;
    this.backdrop.hidden = true;
    document.body.classList.remove('youth-modal-open');
    this.trigger?.focus();
    this.trigger = null;
  }
}

const youthActionGlassModal = new YouthActionGlassModal();

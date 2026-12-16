(function () {
  'use strict';
  const fields = ['focusMin', 'focusSec', 'restMin', 'restSec', 'rounds'];
  const field = id => document.getElementById(id);
  const key = 'pomodoroDurations';
  try {
    const saved = JSON.parse(localStorage.getItem(key)) || {};
    fields.forEach(id => {
      if (typeof saved[id] === 'string') field(id).value = saved[id];
    });
  } catch (_) {}

  field('settings').addEventListener('submit', event => {
    event.preventDefault();
    if (!window.PomodoroDebug.state().running) return;
    try {
      localStorage.setItem(key, JSON.stringify(Object.fromEntries(fields.map(id => [id, field(id).value]))));
    } catch (_) {}
  });

  const phase = field('mobilePhase');
  const time = field('mobileTime');
  const quotation = field('mobileQuotation');
  const quoteText = field('mobileQuote');
  const author = field('mobileAuthor');
  let lastQuote = null;
  window.renderMobileTimer = function (stage, remaining, rounds, quote) {
    const label = stage ? (stage.side ? 'Descanso' : 'Foco') + ' · Ronda ' + (stage.round + 1) + ' de ' + rounds : 'Preparate';
    const clock = TimerCore.format(remaining);
    if (phase.textContent !== label) phase.textContent = label;
    if (time.textContent !== clock) time.textContent = clock;
    document.body.classList.toggle('counting-down', !stage);

    if (quote !== lastQuote) {
      lastQuote = quote;
      quotation.hidden = !quote;
      if (quote) {
        quoteText.textContent = quote.texto;
        author.textContent = quote.autor + ' · ' + quote.referencia;
      }
    }
  };
})();

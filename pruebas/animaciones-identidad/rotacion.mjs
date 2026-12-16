export const actions = [
  { mode: 'descanso', title: 'Camina detrás de la mesa', actor: 1, sheet: 'walk' },
  { mode: 'descanso', title: 'Estira los brazos', actor: 4, sheet: 'stretch' },
  { mode: 'descanso', title: 'Afloja el cuello', actor: 3, sheet: 'restA', row: 0 },
  { mode: 'descanso', title: 'Se tapa la boca al bostezar', actor: 0, sheet: 'restA', row: 1 },
  { mode: 'descanso', title: 'Se reclina', actor: 5, sheet: 'restA', row: 2 },
  { mode: 'descanso', title: 'Toma agua', actor: 6, sheet: 'restA', row: 3 },
  { mode: 'descanso', title: 'Mira hacia la ventana', actor: 4, sheet: 'restB', row: 0 },
  { mode: 'descanso', title: 'Afloja las muñecas', actor: 7, sheet: 'restB', row: 1, keepHead: true },
  { mode: 'descanso', title: 'Limpia sus anteojos', actor: 3, sheet: 'restB', row: 2 },
  { mode: 'descanso', title: 'Acomoda su silla', actor: 5, sheet: 'restB', row: 3 },
  { mode: 'almuerzo', title: 'Se sirve agua', actor: 2, sheet: 'lunch', row: 0, keepHead: true },
  { mode: 'almuerzo', title: 'Pasa la panera', actor: 7, sheet: 'lunch', row: 1, keepHead: true },
  { mode: 'trabajo', title: 'Da vuelta una página', actor: 6, sheet: 'study', row: 0, keepHead: true },
  { mode: 'trabajo', title: 'Subraya', actor: 0, sheet: 'workA', row: 0, keepHead: true },
  { mode: 'trabajo', title: 'Borra y corrige', actor: 1, sheet: 'workA', row: 1, keepHead: true },
  { mode: 'trabajo', title: 'Busca un apunte', actor: 2, sheet: 'workA', row: 2, keepHead: true },
  { mode: 'trabajo', title: 'Compara el libro con la notebook', actor: 4, sheet: 'workA', row: 3 },
  { mode: 'trabajo', title: 'Pega un señalador', actor: 5, sheet: 'workB', row: 0, keepHead: true },
  { mode: 'trabajo', title: 'Usa la calculadora', actor: 7, sheet: 'workB', row: 1, keepHead: true },
  { mode: 'trabajo', title: 'Se acomoda los anteojos', actor: 3, sheet: 'workB', row: 2 },
  { mode: 'trabajo', title: 'Señala un renglón', actor: 2, sheet: 'workB', row: 3 },
  { mode: 'trabajo', title: 'Pasa una hoja', actor: 0, sheet: 'workB', row: 4, keepHead: true },
];

export function createRotation(roster, random = Math.random) {
  const present = new Set(roster);
  const used = new Map();
  let lastActor;
  return mode => {
    const eligible = actions.filter(action => action.mode === mode && present.has(action.actor));
    if (!eligible.length) return null;
    if (!used.has(mode)) used.set(mode, new Set());
    const past = used.get(mode);
    let remaining = eligible.filter(action => !past.has(action));
    if (!remaining.length) {
      past.clear();
      remaining = eligible;
    }
    const anotherActor = remaining.filter(action => action.actor !== lastActor);
    const choices = anotherActor.length ? anotherActor : remaining;
    const action = choices[Math.floor(random() * choices.length)];
    past.add(action);
    lastActor = action.actor;
    return action;
  };
}

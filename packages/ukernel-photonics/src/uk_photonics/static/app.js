export async function mount(root, ui) {
  const mats = await ui.api('materials');
  const columns = [
    { label: 'Material', key: 'name' }, { label: 'Model', key: 'model' },
    { label: 'n', numeric: true, render: m => m.n === null ? '-' : m.n.toFixed(2) },
    { label: 'ε', numeric: true, render: m => m.epsilon === null ? '-' : m.epsilon.toFixed(2) },
    { label: 'Status', render: m => ui.badge(m.status, m.status === 'exact' ? 'success' : 'warning') },
    { label: 'Note', key: 'note' }];
  const card = ui.card('Material registry');
  card.append(ui.table(columns, mats));
  root.append(
    ui.pageHeader({ title: 'Photonics', description: 'Computational photonics: a material registry shared by installable solvers.' }),
    ui.notice('Constant indices are indicative approximations for teaching and scale-free band-structure studies. They are not validated experimental optical data.', { tone: 'warning' }),
    card);
}

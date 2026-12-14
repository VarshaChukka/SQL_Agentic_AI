export function dateGroup(value, now = new Date()) {
  const day = d => Date.UTC(d.getFullYear(), d.getMonth(), d.getDate());
  const age = (day(now) - day(new Date(value))) / 86400000;
  if (age <= 0) return 'Today';
  if (age === 1) return 'Yesterday';
  if (age <= 7) return 'Previous 7 Days';
  if (age <= 30) return 'Previous 30 Days';
  return 'Older';
}

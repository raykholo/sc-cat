// The host's work limit (crates/craft-plugin/src/shader.rs, LOOP_BUDGET): every loop turn and every call of the
// plugin's own functions spends one of 1024 per pixel. Past that a loop ends and a call returns zero at once, so
// a rule that comes late in a frame silently answers "no". The host adds this to the compiled shader; the same is
// added to the source here, so the walk test sees what the app does.
export const BUDGET = 1024;
const SPEND = out => ` if (sc_loop_budget == 0u) { ${out} } sc_loop_budget -= 1u;`;
const close = (text, at) => { // the index after the bracket that closes the one at `at`
  const open = text[at], end = open === '(' ? ')' : '}';
  for (let depth = 0, i = at; i < text.length; i++) {
    if (text[i] === open) depth++;
    else if (text[i] === end && --depth === 0) return i + 1;
  }
  throw new Error('unbalanced shader source');
};
export const withBudget = source => {
  const text = source.replace(/\/\*[\s\S]*?\*\//g, '').replace(/\/\/[^\n]*/g, '');
  const put = [], zeros = [];
  for (const m of text.matchAll(/\bfn\s+\w+\s*\(/g)) {
    const after = close(text, m.index + m[0].length - 1), body = text.indexOf('{', after);
    const type = text.slice(after, body).replace('->', '').trim();
    // The zero value has a name of its own: in a packed shader a parameter can have the same letter as the type.
    if (type) zeros.push(`const sc_zero_${zeros.length} = ${type}();`);
    put.push([body + 1, SPEND(type ? `return sc_zero_${zeros.length - 1};` : 'return;')]);
  }
  for (const m of text.matchAll(/\b(for|while)\s*\(/g)) {
    const body = text.indexOf('{', close(text, m.index + m[0].length - 1));
    put.push([body + 1, SPEND('break;')]);
  }
  for (const m of text.matchAll(/\bloop\s*\{/g)) put.push([m.index + m[0].length, SPEND('break;')]);
  let out = text;
  for (const [at, code] of put.sort((a, b) => b[0] - a[0])) out = out.slice(0, at) + code + out.slice(at);
  return `${out}\n${zeros.join('\n')}\n`;
};

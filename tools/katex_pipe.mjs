import katex from 'katex';
import readline from 'node:readline';

const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });

rl.on('line', (line) => {
  if (!line) return;
  try {
    const { tex, displayMode } = JSON.parse(line);
    const html = katex.renderToString(tex, {
      displayMode: Boolean(displayMode),
      throwOnError: false,
      strict: false,
    });
    process.stdout.write(JSON.stringify({ html }) + '\n');
  } catch (err) {
    process.stdout.write(JSON.stringify({ html: null, error: String(err) }) + '\n');
  }
});

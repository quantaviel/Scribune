'use strict';
const { spawn } = require('node:child_process');
const readline = require('node:readline');

function runScribune(executable, repo, args, terminalEvents, onEvent, log) {
    return new Promise((resolve, reject) => {
        const child = spawn(executable, [...args, '--repo', repo, '--json'], {
            cwd: repo, shell: false, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe']
        });
        let outcome;
        let protocolError;
        let details = '';
        const lines = readline.createInterface({ input: child.stdout });
        lines.on('line', line => {
            try {
                const event = JSON.parse(line);
                if (terminalEvents.includes(event.event)) outcome = event;
                onEvent(event);
            } catch (error) { protocolError = error; }
        });
        child.stderr.setEncoding('utf8');
        child.stderr.on('data', chunk => {
            details = (details + chunk).slice(-16000);
            log(chunk);
        });
        child.once('error', reject);
        child.once('close', code => {
            lines.close();
            if (code !== 0) return reject(new Error(details.trim() || `Scribune exited with code ${code}.`));
            if (protocolError || !outcome) return reject(new Error('Could not read the Scribune CLI response. Reinstall the extension.'));
            resolve(outcome);
        });
    });
}
module.exports = { runScribune };

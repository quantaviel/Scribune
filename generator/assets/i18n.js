const uiMessages = JSON.parse(document.querySelector('#ui-messages').textContent);
const uiPlurals = new Intl.PluralRules(document.documentElement.lang);
const uiText = (key, values = {}) => {
  const message = uiMessages[key];
  const template = typeof message === 'string' ? message : message[uiPlurals.select(values.count)];
  return template.replace(/\{(\w+)\}/g, (_, name) => String(values[name]));
};

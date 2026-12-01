/** Kleine helper: bouwt elementen zonder innerHTML, zodat data nooit als HTML wordt geïnterpreteerd. */
export function el<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  props: { className?: string; text?: string; attrs?: Record<string, string> } = {},
  children: (Node | string)[] = []
): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  if (props.className) node.className = props.className;
  if (props.text !== undefined) node.textContent = props.text;
  for (const [k, v] of Object.entries(props.attrs ?? {})) node.setAttribute(k, v);
  for (const c of children) node.append(c);
  return node;
}

export function safeLink(href: string, text: string): HTMLAnchorElement {
  const a = el("a", { text, attrs: { rel: "noopener noreferrer", target: "_blank" } });
  if (/^https:\/\//.test(href)) a.href = href;
  return a;
}

export function byId<T extends HTMLElement>(id: string): T {
  const node = document.getElementById(id);
  if (!node) throw new Error(`Element #${id} ontbreekt in index.html`);
  return node as T;
}

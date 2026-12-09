// Every word the app shows comes from i18n/strings.ts, so switching language switches
// everything. This rule catches text written straight into a component.

const LETTER = /\p{L}/u;
const HEBREW = /[֐-׿]/;
const TEXT_ATTRIBUTES = new Set([
  "alt",
  "aria-description",
  "aria-label",
  "aria-placeholder",
  "aria-roledescription",
  "aria-valuetext",
  "label",
  "placeholder",
  "title",
]);

const hasWords = (text) => typeof text === "string" && LETTER.test(text);
const quasisHaveWords = (node) => node.quasis.some((q) => hasWords(q.value.cooked));

const noLiteralText = {
  meta: {
    type: "problem",
    docs: { description: "User-facing text must come from i18n/strings.ts" },
  },
  create(context) {
    const report = (node, what) =>
      context.report({ node, message: `${what}: move it to i18n/strings.ts.` });
    const textValue = (node) =>
      node?.type === "Literal"
        ? hasWords(node.value)
        : node?.type === "TemplateLiteral" && quasisHaveWords(node);
    return {
      JSXText(node) {
        if (hasWords(node.value)) report(node, "Text written in JSX");
      },
      JSXExpressionContainer(node) {
        if (node.parent?.type !== "JSXAttribute" && textValue(node.expression))
          report(node, "Text written in JSX");
      },
      JSXAttribute(node) {
        const name = node.name?.name;
        if (!TEXT_ATTRIBUTES.has(name)) return;
        const value =
          node.value?.type === "JSXExpressionContainer" ? node.value.expression : node.value;
        if (textValue(value)) report(node, `Text written in ${name}`);
      },
      Literal(node) {
        if (typeof node.value === "string" && HEBREW.test(node.value))
          report(node, "Hebrew written in code");
      },
      TemplateLiteral(node) {
        if (node.quasis.some((q) => HEBREW.test(q.value.cooked ?? "")))
          report(node, "Hebrew written in code");
      },
    };
  },
};

export default {
  meta: { name: "scrollspot" },
  rules: { "no-literal-text": noLiteralText },
};

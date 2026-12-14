import react from "eslint-plugin-react";
export default [
  {
    files: ["src/**/*.{js,jsx}"],
    languageOptions: {
      parserOptions: { ecmaFeatures: { jsx: true } },
      globals: {
        fetch: "readonly",
        URLSearchParams: "readonly",
        FormData: "readonly",
        document: "readonly",
        window: "readonly",
      },
    },
    plugins: { react },
    rules: {
      "no-undef": "error",
      "no-unused-vars": "error",
      "react/jsx-uses-vars": "error",
      "react/jsx-no-undef": "error",
      "react/jsx-key": "error",
    },
  },
];

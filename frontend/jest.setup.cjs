require('@testing-library/jest-dom');

const React = require('react');

jest.mock('next/link', () => ({
  __esModule: true,
  default: function MockLink({ children, href, ...rest }) {
    return React.createElement('a', { href, ...rest }, children);
  },
}));

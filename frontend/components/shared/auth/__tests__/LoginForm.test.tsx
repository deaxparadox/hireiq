import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { LoginForm } from '../LoginForm';

describe('LoginForm', () => {
  const baseProps = {
    email: '',
    password: '',
    showPassword: false,
    onEmailChange: jest.fn(),
    onPasswordChange: jest.fn(),
    onToggleShowPassword: jest.fn(),
    onSubmit: jest.fn((e: React.FormEvent) => {
      e.preventDefault();
    }),
    onOpenForgotPassword: jest.fn(),
    isSubmitting: false,
    formError: null,
    authError: null,
    isEmailConfirmed: false,
  };

  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('renders email and password fields and welcome copy', () => {
    render(<LoginForm {...baseProps} />);
    expect(screen.getByRole('heading', { name: /welcome back/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/email/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/^password$/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /sign in/i })).toBeInTheDocument();
  });

  it('disables submit when fields are empty', () => {
    render(<LoginForm {...baseProps} />);
    expect(screen.getByRole('button', { name: /sign in/i })).toBeDisabled();
  });

  it('enables submit when email and password are non-empty', () => {
    render(
      <LoginForm {...baseProps} email="hello@example.com" password="secret" />
    );
    expect(screen.getByRole('button', { name: /sign in/i })).not.toBeDisabled();
  });

  it('shows auth and form errors in alert regions', () => {
    render(
      <LoginForm
        {...baseProps}
        email="x@y.com"
        password="p"
        authError="Bad credentials."
        formError="Please retry."
      />
    );
    expect(screen.getByText('Bad credentials.')).toHaveAttribute('role', 'alert');
    expect(screen.getByText('Please retry.')).toHaveAttribute('role', 'alert');
  });

  it('calls onSubmit when the form is submitted', () => {
    const onSubmit = jest.fn((e: React.FormEvent<HTMLFormElement>) => {
      e.preventDefault();
    });
    render(
      <LoginForm
        {...baseProps}
        email="t@t.com"
        password="pw"
        onSubmit={onSubmit}
      />
    );
    fireEvent.click(screen.getByRole('button', { name: /sign in/i }));
    expect(onSubmit).toHaveBeenCalledTimes(1);
  });
});

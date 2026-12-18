import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { Button } from "@/components/common/Button";
import { Input } from "@/components/common/Input";
import { Label } from "@/components/common/Label";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/common/Card";
import { toast } from "sonner";
import { ApiError, confirmPasswordReset } from "@/lib/api";
import "@/assets/styles/pages/ResetPasswordPage.scss";

export function ResetPasswordPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const uid = searchParams.get("uid");
  const token = searchParams.get("token");

  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [success, setSuccess] = useState(false);
  const [formError, setFormError] = useState(null);
  const [fieldErrors, setFieldErrors] = useState({});

  if (!uid || !token) {
    return (
      <Card className="reset-password-page__card">
        <CardHeader className="reset-password-page__header">
          <CardTitle className="reset-password-page__title">Invalid reset link</CardTitle>
          <CardDescription>The password reset link is invalid or incomplete</CardDescription>
        </CardHeader>
        <CardContent className="reset-password-page__content">
          <div className="reset-password-page__error-alert" role="alert">
            This link is missing required security tokens. Please request a new password reset link from the sign-in page.
          </div>
          <Button
            type="button"
            className="reset-password-page__submit"
            onClick={() => navigate("/login")}
          >
            Back to sign in
          </Button>
        </CardContent>
      </Card>
    );
  }

  if (success) {
    return (
      <Card className="reset-password-page__card">
        <CardHeader className="reset-password-page__header">
          <CardTitle className="reset-password-page__title">Password reset complete</CardTitle>
          <CardDescription>Your account password has been updated</CardDescription>
        </CardHeader>
        <CardContent className="reset-password-page__content">
          <div className="reset-password-page__success" role="status">
            Your password has been reset successfully. You can now sign in with your new credentials.
          </div>
          <Button
            type="button"
            className="reset-password-page__submit"
            onClick={() => navigate("/login")}
          >
            Sign in
          </Button>
        </CardContent>
      </Card>
    );
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setFormError(null);
    setFieldErrors({});

    if (!newPassword) {
      toast.error("Please enter a new password.");
      return;
    }

    if (newPassword.length < 8) {
      const msg = "Password must be at least 8 characters long.";
      toast.error(msg);
      setFieldErrors({ new_password: [msg] });
      return;
    }

    if (newPassword !== confirmPassword) {
      const msg = "Passwords do not match.";
      toast.error(msg);
      setFieldErrors({ confirm_password: [msg] });
      return;
    }

    setLoading(true);
    try {
      await confirmPasswordReset(uid, token, newPassword);
      toast.success("Password reset successfully. Please sign in.");
      setSuccess(true);
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.errors) {
          setFieldErrors(err.errors);
        }
        const msg = err.message || "Failed to reset password. The link may have expired.";
        setFormError(msg);
        toast.error(msg);
      } else {
        const msg = "Unable to connect to server. Please try again.";
        setFormError(msg);
        toast.error(msg);
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <Card className="reset-password-page__card">
      <CardHeader className="reset-password-page__header">
        <CardTitle className="reset-password-page__title">Set new password</CardTitle>
        <CardDescription>Enter a new password for your account</CardDescription>
      </CardHeader>
      <CardContent className="reset-password-page__content">
        {formError && (
          <div className="reset-password-page__error-alert" role="alert">
            {formError}
          </div>
        )}
        <form onSubmit={handleSubmit} className="reset-password-page__form">
          <div className="reset-password-page__field">
            <Label htmlFor="new-password">New password</Label>
            <Input
              id="new-password"
              name="new_password"
              type="password"
              autoComplete="new-password"
              placeholder="••••••••"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              required
              minLength={8}
              disabled={loading}
            />
            {fieldErrors.new_password && (
              <p className="reset-password-page__field-error">{fieldErrors.new_password[0]}</p>
            )}
          </div>
          <div className="reset-password-page__field">
            <Label htmlFor="confirm-password">Confirm new password</Label>
            <Input
              id="confirm-password"
              name="confirm_password"
              type="password"
              autoComplete="new-password"
              placeholder="••••••••"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              required
              minLength={8}
              disabled={loading}
            />
            {fieldErrors.confirm_password && (
              <p className="reset-password-page__field-error">{fieldErrors.confirm_password[0]}</p>
            )}
          </div>
          <Button type="submit" className="reset-password-page__submit" disabled={loading}>
            {loading ? "Resetting password..." : "Reset password"}
          </Button>
        </form>
        <p className="reset-password-page__footer">
          Remember your password?{" "}
          <Link to="/login">Sign in</Link>
        </p>
      </CardContent>
    </Card>
  );
}

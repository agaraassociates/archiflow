import { useState } from "react";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Button } from "@/components/common/Button";
import { Input } from "@/components/common/Input";
import { Label } from "@/components/common/Label";
import { toast } from "sonner";
import { requestPasswordReset, ApiError } from "@/lib/api";
import "@/assets/styles/components/ForgotPasswordDialog.scss";

export function ForgotPasswordDialog({ open, onOpenChange }) {
  const [email, setEmail] = useState("");
  const [loading, setLoading] = useState(false);
  const [submitted, setSubmitted] = useState(false);

  function handleClose(nextOpen) {
    if (!nextOpen) {
      // Reset state on close
      setTimeout(() => {
        setEmail("");
        setSubmitted(false);
        setLoading(false);
      }, 200);
    }
    onOpenChange?.(nextOpen);
  }

  async function handleSubmit(e) {
    e.preventDefault();
    const trimmed = email.trim();
    if (!trimmed) {
      toast.error("Please enter your email address.");
      return;
    }

    setLoading(true);
    try {
      const res = await requestPasswordReset(trimmed);
      const msg = res?.message || "If an account with that email exists, reset instructions have been sent.";
      toast.success("Reset instructions sent.");
      setSubmitted(true);
    } catch (err) {
      if (err instanceof ApiError && err.status === 429) {
        toast.error("Too many reset attempts. Please try again later.");
        return;
      }
      if (err instanceof ApiError && err.status === 400) {
        toast.error(err.message || "Please enter a valid email address.");
        return;
      }
      toast.error(err instanceof ApiError ? err.message : "Unable to request password reset. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <Dialog open={open} onOpenChange={handleClose}>
      <DialogContent className="forgot-password-dialog">
        <DialogHeader>
          <DialogTitle>Reset your password</DialogTitle>
        </DialogHeader>

        {submitted ? (
          <div className="forgot-password-dialog__form">
            <div className="forgot-password-dialog__success" role="status">
              If an account with that email exists, reset instructions have been sent. Please check your inbox and follow the link to set a new password.
            </div>
            <div className="forgot-password-dialog__actions">
              <Button type="button" variant="outline" onClick={() => handleClose(false)}>
                Close
              </Button>
            </div>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="forgot-password-dialog__form">
            <p className="forgot-password-dialog__description">
              Enter the email address associated with your Agara Architect workspace. We will send you instructions to reset your password.
            </p>
            <div className="forgot-password-dialog__field">
              <Label htmlFor="forgot-email">Email address</Label>
              <Input
                id="forgot-email"
                name="email"
                type="email"
                placeholder="admin@example.com"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                disabled={loading}
                autoFocus
              />
            </div>
            <div className="forgot-password-dialog__actions">
              <Button
                type="button"
                variant="outline"
                onClick={() => handleClose(false)}
                disabled={loading}
              >
                Cancel
              </Button>
              <Button type="submit" disabled={loading || !email.trim()}>
                {loading ? "Sending link..." : "Send reset link"}
              </Button>
            </div>
          </form>
        )}
      </DialogContent>
    </Dialog>
  );
}

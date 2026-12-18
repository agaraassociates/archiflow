import { useNavigate, useSearchParams } from "react-router-dom";
import { useState } from "react";
import { Button } from "@/components/common/Button";
import { Input } from "@/components/common/Input";
import { Label } from "@/components/common/Label";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/common/Card";
import { toast } from "sonner";
import { sanitizeRedirectPath, setAuth } from "@/lib/auth/session";
import { ApiError, login } from "@/lib/api";
import { ForgotPasswordDialog } from "@/components/auth/ForgotPasswordDialog";
import "@/assets/styles/pages/LoginPage.scss";

export function LoginPage() {
    const navigate = useNavigate();
    const [searchParams] = useSearchParams();
    const redirect = sanitizeRedirectPath(searchParams.get("redirect"));
    const [loading, setLoading] = useState(false);
    const [forgotModalOpen, setForgotModalOpen] = useState(false);

    async function handleSubmit(e) {
        e.preventDefault();
        setLoading(true);
        const form = new FormData(e.currentTarget);
        const email = String(form.get("email") ?? "").trim();
        const password = String(form.get("password") ?? "");

        try {
            const { token, user } = await login(email, password);
            setAuth({ token, user });
            toast.success("Welcome back to ArchiFlow.");
            navigate(redirect, { replace: true });
        }
        catch (error) {
            if (error instanceof ApiError && error.status === 401) {
                toast.error("Invalid email or password.");
                return;
            }

            if (error instanceof ApiError && error.status === 400) {
                toast.error(error.message || "Please check your email and password.");
                return;
            }

            toast.error(error instanceof ApiError ? error.message : "Unable to sign in.");
        }
        finally {
            setLoading(false);
        }
    }

    return (
      <>
        <Card className="login-page__card">
          <CardHeader className="login-page__header">
            <CardTitle className="login-page__title">Welcome back</CardTitle>
            <CardDescription>Sign in to your Agara Admin workspace</CardDescription>
          </CardHeader>
          <CardContent className="login-page__content">
            <form onSubmit={handleSubmit} className="login-page__form">
              <div className="login-page__field">
                <Label htmlFor="email">Email</Label>
                <Input id="email" name="email" type="email" placeholder="admin@example.com" autoComplete="email" required/>
              </div>
              <div className="login-page__field">
                <div className="login-page__field-header">
                  <Label htmlFor="password">Password</Label>
                  <button
                    type="button"
                    className="login-page__forgot-btn"
                    onClick={() => setForgotModalOpen(true)}
                  >
                    Forgot password?
                  </button>
                </div>
                <Input id="password" name="password" type="password" autoComplete="current-password" required/>
              </div>
              <Button type="submit" className="login-page__submit" disabled={loading}>
                {loading ? "Signing in..." : "Sign in"}
              </Button>
            </form>
          </CardContent>
        </Card>
        <ForgotPasswordDialog open={forgotModalOpen} onOpenChange={setForgotModalOpen} />
      </>
    );
}

import "./globals.css";
import AuthShell from "../components/AuthShell";

export const metadata = {
  title: "Project & Task Manager",
  description: "Internal tool for tracking projects, tasks, and team workload.",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>
        <AuthShell>{children}</AuthShell>
      </body>
    </html>
  );
}

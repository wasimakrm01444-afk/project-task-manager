import "./globals.css";
import Navbar from "../components/Navbar";

export const metadata = {
  title: "Project & Task Manager",
  description: "Internal tool for tracking projects, tasks, and team workload.",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>
        <Navbar />
        <main className="pageContainer">{children}</main>
      </body>
    </html>
  );
}

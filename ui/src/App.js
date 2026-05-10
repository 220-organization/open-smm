import React from "react";
import { NavLink, Route, Routes } from "react-router-dom";
import { motion } from "framer-motion";
import InboxPage from "./pages/InboxPage";
import JobDetailPage from "./pages/JobDetailPage";
import PostsPage from "./pages/PostsPage";
import BrandPage from "./pages/BrandPage";

function Layout({ children }) {
  return (
    <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      <header
        style={{
          padding: "12px 20px",
          borderBottom: "1px solid #2a2f3a",
          display: "flex",
          gap: 16,
          alignItems: "center",
        }}
      >
        <strong>Open SMM</strong>
        <nav style={{ display: "flex", gap: 12 }}>
          <NavLink to="/" end>
            Inbox
          </NavLink>
          <NavLink to="/posts">Posts</NavLink>
          <NavLink to="/brand">Brand</NavLink>
        </nav>
      </header>
      <main style={{ padding: 20, flex: 1 }}>{children}</main>
    </div>
  );
}

export default function App() {
  return (
    <Layout>
      <Routes>
        <Route
          path="/"
          element={
            <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
              <InboxPage />
            </motion.div>
          }
        />
        <Route path="/jobs/:id" element={<JobDetailPage />} />
        <Route path="/posts" element={<PostsPage />} />
        <Route path="/brand" element={<BrandPage />} />
      </Routes>
    </Layout>
  );
}

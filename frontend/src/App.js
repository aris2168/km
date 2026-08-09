import "@/App.css";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import ExportDashboard from "@/pages/ExportDashboard";
import { Toaster } from "@/components/ui/sonner";

function App() {
  return (
    <div className="App">
      <Toaster position="top-right" theme="dark" richColors />
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<ExportDashboard />} />
        </Routes>
      </BrowserRouter>
    </div>
  );
}

export default App;

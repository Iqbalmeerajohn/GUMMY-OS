import type { Metadata } from "next";

import { Demo } from "@/components/proof/Demo";

export const metadata: Metadata = {
  title: "Demo",
  description:
    "See GUMMY prove its answers, travel back through its memory and survive real attacks. No account needed.",
};

export default function DemoPage() {
  return <Demo />;
}

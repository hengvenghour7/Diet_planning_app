"use client";

import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { getUserIdFromToken } from "@/lib/auth";

export default function UserLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const router = useRouter();
  const pathname = usePathname();
  const [authorizedPath, setAuthorizedPath] = useState<string | null>(null);

  useEffect(() => {
    if (!getUserIdFromToken()) {
      localStorage.removeItem("access_token");
      setAuthorizedPath(null);
      const returnTo = pathname + window.location.search;
      router.replace(`/login?returnTo=${encodeURIComponent(returnTo)}`);
      return;
    }

    setAuthorizedPath(pathname);
  }, [pathname, router]);

  return authorizedPath === pathname ? children : null;
}

import StudioApp from "@/components/StudioApp";
import { loadStudioBundle } from "@/lib/studio-data";

export const dynamic = "force-dynamic";

export default function HomePage() {
  const bundle = loadStudioBundle();
  return <StudioApp bundle={bundle} />;
}

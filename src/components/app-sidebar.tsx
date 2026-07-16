import { Link, useRouterState } from "@tanstack/react-router";
import {
  Activity,
  FolderKanban,
  Files,
  Gauge,
  FlaskConical,
  ShieldCheck,
  Zap,
  Package,
  Puzzle,
  FileBarChart,
  Settings,
  Sparkles,
  Bot,
} from "lucide-react";


import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  useSidebar,
} from "@/components/ui/sidebar";

type NavItem = { title: string; url: string; icon: typeof Activity };

const overview: NavItem[] = [
  { title: "Dashboard", url: "/", icon: Activity },
  { title: "Projects", url: "/projects", icon: FolderKanban },
  { title: "Files", url: "/files", icon: Files },
];

const quality: NavItem[] = [
  { title: "Coverage", url: "/coverage", icon: Gauge },
  { title: "Tests", url: "/tests", icon: FlaskConical },
  { title: "Security", url: "/security", icon: ShieldCheck },
  { title: "Performance", url: "/performance", icon: Zap },
];

const platform: NavItem[] = [
  { title: "AI Chat", url: "/chat", icon: Bot },
  { title: "Dependencies", url: "/dependencies", icon: Package },
  { title: "Plugins", url: "/plugins", icon: Puzzle },
  { title: "Reports", url: "/reports", icon: FileBarChart },
  { title: "Settings", url: "/settings", icon: Settings },
];


export function AppSidebar() {
  const { state } = useSidebar();
  const collapsed = state === "collapsed";
  const pathname = useRouterState({ select: (s) => s.location.pathname });

  const renderGroup = (label: string, items: NavItem[]) => (
    <SidebarGroup>
      {!collapsed && <SidebarGroupLabel>{label}</SidebarGroupLabel>}
      <SidebarGroupContent>
        <SidebarMenu>
          {items.map((item) => {
            const active =
              item.url === "/"
                ? pathname === "/"
                : pathname === item.url || pathname.startsWith(item.url + "/");
            return (
              <SidebarMenuItem key={item.title}>
                <SidebarMenuButton asChild isActive={active} tooltip={item.title}>
                  <Link to={item.url} className="flex items-center gap-2">
                    <item.icon className="h-4 w-4 shrink-0" />
                    {!collapsed && <span className="truncate">{item.title}</span>}
                  </Link>
                </SidebarMenuButton>
              </SidebarMenuItem>
            );
          })}
        </SidebarMenu>
      </SidebarGroupContent>
    </SidebarGroup>
  );

  return (
    <Sidebar collapsible="icon">
      <SidebarHeader>
        <div className="flex items-center gap-2 px-2 py-1.5">
          <div className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-primary text-primary-foreground">
            <Sparkles className="h-4 w-4" />
          </div>
          {!collapsed && (
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold">Quality Suite</p>
              <p className="truncate text-xs text-muted-foreground">
                Engineering platform
              </p>
            </div>
          )}
        </div>
      </SidebarHeader>
      <SidebarContent>
        {renderGroup("Overview", overview)}
        {renderGroup("Quality", quality)}
        {renderGroup("Platform", platform)}
      </SidebarContent>
      <SidebarFooter>
        {!collapsed && (
          <div className="px-2 pb-1 text-[10px] text-muted-foreground">
            v1.0 · main branch
          </div>
        )}
      </SidebarFooter>
    </Sidebar>
  );
}

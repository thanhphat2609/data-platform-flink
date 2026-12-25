// The menu: pages in groups, the theme, and who is signed in. It folds to a rail of icons.
import { KeyRound, LogOut, Moon, PanelLeftClose, PanelLeftOpen, Sun } from "lucide-react";
import { useState } from "react";
import { NavLink } from "react-router-dom";
import { useAuth, useMay } from "../auth";
import { NAV } from "../nav";
import { isDark, setTheme } from "../theme";
import { Brand } from "./Brand";
import { PasswordDialog } from "./PasswordDialog";

function ThemeButton() {
  const [dark, setDark] = useState(isDark);
  const label = dark ? "Light theme" : "Dark theme";
  const change = () => {
    setTheme(dark ? "light" : "dark");
    setDark(!dark);
  };
  return (
    <button className="nav-item nav-item--button" type="button" title={label} onClick={change}>
      {dark ? <Sun size={16} aria-hidden="true" /> : <Moon size={16} aria-hidden="true" />}
      <span>{label}</span>
    </button>
  );
}

export function Sidebar({ rail, onRail }: { rail: boolean; onRail: (rail: boolean) => void }) {
  const { me, signOut } = useAuth();
  const { admin } = useMay();
  const [changing, setChanging] = useState(false); // the own password
  const pages = NAV.filter((item) => admin || !item.admin);
  const groups = [...new Set(pages.map((item) => item.group))];
  const Toggle = rail ? PanelLeftOpen : PanelLeftClose;
  const fold = rail ? "Show the menu" : "Fold the menu";
  return (
    <nav className="sidebar" aria-label="Main">
      <Brand />
      {groups.map((group) => (
        <div className="nav-group" role="group" aria-label={group} key={group}>
          <div className="nav-group__title" aria-hidden="true">
            {group}
          </div>
          {pages
            .filter((item) => item.group === group)
            .map(({ to, label, Icon }) => (
              <NavLink
                key={to}
                to={to}
                title={label}
                className={({ isActive }) => `nav-item${isActive ? " nav-item--active" : ""}`}
              >
                <Icon size={16} aria-hidden="true" />
                <span>{label}</span>
              </NavLink>
            ))}
        </div>
      ))}
      <div className="sidebar__end">
        <ThemeButton />
        <button
          className="nav-item nav-item--button"
          type="button"
          title={`Change the password of ${me.email}`}
          onClick={() => setChanging(true)}
        >
          <KeyRound size={16} aria-hidden="true" />
          <span>Change password</span>
        </button>
        <button className="nav-item nav-item--button" type="button" title={`Sign out ${me.email}`} onClick={signOut}>
          <LogOut size={16} aria-hidden="true" />
          <span>Sign out {me.name}</span>
        </button>
        <button
          className="nav-item nav-item--button nav-item--fold"
          type="button"
          title={fold}
          aria-expanded={!rail}
          onClick={() => onRail(!rail)}
        >
          <Toggle size={16} aria-hidden="true" />
          <span>{fold}</span>
        </button>
      </div>
      {changing && <PasswordDialog onClose={() => setChanging(false)} />}
    </nav>
  );
}

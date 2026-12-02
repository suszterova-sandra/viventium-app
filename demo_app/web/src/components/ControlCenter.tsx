import { type CSSProperties } from "react";
import { agentAccess, useApp } from "../AppContext";
import { agentStyle, SKILL_LABEL } from "../constants";
import { Icon, type IconName } from "../icons";
import { logoTile, themeVars } from "../theme";
import type { OverviewWorkspace, Persona, TierKey } from "../types";

/** client_id (workspace data filter value) -> name */
const CLIENT_NAMES: Record<string, string> = {
  gulfstream: "Gulfstream Home",
  brightwater: "Brightwater",
  harborview: "Harborview",
};
const clientName = (id: string) => CLIENT_NAMES[id] || id;

const TIERS: { key: Exclude<TierKey, "admin">; title: string; what: string; isolation: string; can: string }[] = [
  {
    key: "ai",
    title: "Analyze + AI",
    what: "Self-service tier (premium carriers): Exzeo's standard dashboards in the carrier's theme, plus Analytical Designer, own dashboards and AI-built visualizations.",
    isolation: "Workspace data filter = this carrier only",
    can: "ANALYZE + AI Assistant",
  },
  {
    key: "base",
    title: "View + AI",
    what: "Carrier executives: Exzeo's standard dashboards plus anything built only for them, in the carrier's theme; ask the AI Assistant, set alerts and scheduled PDFs. Nothing is saved.",
    isolation: "Workspace data filter = this carrier only",
    can: "VIEW + AI Assistant",
  },
];

const LAYERS: { icon: IconName; title: string; question: string; how: string; example: string }[] = [
  { icon: "shield", title: "Carrier", question: "Whose data?", how: "Workspace data filter on client_id, one carrier workspace each", example: "Rachel sees only Brightwater; Jordan (Customer Success) sees every carrier" },
  { icon: "dashboard", title: "Standard + client-only", question: "Which dashboards?", how: "Six standard dashboards built once in the Exzeo template and inherited; client-only templates live in the carrier's own workspace", example: "Brightwater alone has Service Capacity & SLA Recovery, until it is promoted to all" },
  { icon: "sparkles", title: "Permissions", question: "What can they do?", how: "Groups per persona: VIEW + AI for carriers, ANALYZE for Customer Success, MANAGE for the Data team", example: "Rachel asks the AI but cannot save; Jordan builds ad hoc dashboards" },
  { icon: "tag", title: "AI memory & knowledge", question: "What does 'loss ratio' mean?", how: "AI memory and a knowledge guide set once on the template, plus per-carrier context", example: "Loss ratio = incurred / earned, always split CAT vs non-CAT" },
  { icon: "lock", title: "White-label", question: "Whose brand?", how: "Theme and colour palette per carrier workspace", example: "Each carrier sees its own colours" },
];

const has = (perms: string[], ...want: string[]) => perms.includes("MANAGE") || want.some((w) => perms.includes(w));

function Check({ on, label }: { on: boolean; label?: string }) {
  return on ? <span className="cc-yes" title={label}>✓</span> : <span className="cc-no" title={label}>—</span>;
}

function WsCard({ w, isParent, users }: { w: OverviewWorkspace; isParent?: boolean; users: Persona[] }) {
  const { overview, navigate } = useApp();
  const t = w.themeId ? overview.themes[w.themeId] : undefined;
  const v = themeVars(t);
  const style = {
    "--t-bg": v["--ws-surface"],
    "--t-text": v["--ws-text"],
    "--t-muted": v["--ws-muted"],
    "--t-panel": v["--ws-panel"],
    "--t-line": v["--ws-line"],
    "--t-primary": v["--ws-primary"],
  } as CSSProperties;
  const clients = overview.wdfs.flatMap((f) => f.values[w.id] || []);

  return (
    <button className={`ws-card ${isParent ? "parent" : ""}`} style={style} onClick={() => navigate({ view: "ws", ws: w.id, tab: "home" })}>
      <div className="band" style={t?.cover ? { backgroundImage: `url('${t.cover}')` } : undefined}>
        <div className={`logo ${t?.logo ? "" : "dark"}`} style={{ background: logoTile(t) }}>
          {t?.logo ? <img src={t.logo} alt="" /> : <span style={{ color: v["--ws-primary"], fontWeight: 800 }}>GD</span>}
        </div>
      </div>
      <div className="body">
        <div className="t">{w.name.split(" · ")[0]}</div>
        <div className="s">
          <code>{w.id.length > 20 ? "parent" : w.id}</code> · {w.dashboards.length} dashboards {isParent ? "authored here" : "inherited"}
        </div>
        <dl className="kv">
          <dt>{isParent ? "Data" : "Data scope"}</dt>
          <dd>
            {isParent ? <span className="tchip">All brands, unfiltered</span> : clients.map((c) => <span key={c} className="tchip">{clientName(c)}</span>)}
          </dd>
          <dt>Users</dt>
          <dd className="people">
            {users.length ? (
              users.map((p) => (
                <span key={p.id} className={`avatar sm ${p.tierKey}`} title={`${p.name} · ${p.role}`}>
                  {p.initials}
                </span>
              ))
            ) : (
              <span className="tchip">{isParent ? "FranConnect team" : "—"}</span>
            )}
          </dd>
        </dl>
      </div>
    </button>
  );
}

export function ControlCenter() {
  const { overview: o, personas, personaWsPerms, groupName, switchPersona, toast } = useApp();
  const parent = o.workspaces.find((w) => w.isParent);
  // Exzeo's internal personas (Data & Analytics, Customer Success) work across carriers; carrier users sit in one workspace
  const users = personas.filter((p) => p.client !== "Exzeo");
  const team = personas.filter((p) => p.client === "Exzeo");
  const usersIn = (wsId: string) => users.filter((p) => p.workspace === wsId);
  const tierOf = (w: OverviewWorkspace) => usersIn(w.id)[0]?.tierKey;
  const children = o.workspaces.filter((w) => !w.isParent).sort((a, b) => a.name.localeCompare(b.name));
  const unused = children.filter((w) => !tierOf(w));
  const featured = o.agents.filter((a) => a.conference);
  const permsOf = (p: Persona) => {
    const live = personaWsPerms(p.id, p.workspace);
    return live.length ? live : p.permissions;
  };

  return (
    <div className="page cc">
      <section className="cc-hero">
        <div>
          <div className="chip glass" style={{ marginBottom: 10 }}>Exzeo · Data & Analytics view</div>
          <h1>One template, every carrier</h1>
          <p>
            One semantic layer over platform and embedded-services data, one metric store, the standard dashboards and the AI context are built once in the
            Exzeo template and inherited by every carrier workspace. Client-only templates sit in one carrier's workspace until they are promoted; data filters
            and permissions decide what each persona sees and can do.
          </p>
        </div>
        <div className="stats">
          <div className="stat"><b>{parent?.dashboards.length ?? 0}</b><span>standard dashboards</span></div>
          <div className="stat"><b>{children.length}</b><span>carrier workspaces</span></div>
          <div className="stat"><b>{Object.keys(o.themes).length}</b><span>white-label themes</span></div>
          <div className="stat"><b>{users.length}</b><span>demo users</span></div>
        </div>
      </section>

      <div className="section-title">
        <h2>1 · Carrier workspaces by access</h2>
        <span className="muted small">Click a workspace to open it as admin. Switch user at the top to see it as that user.</span>
      </div>
      <div className="cc-template">
        {parent && <WsCard w={parent} isParent users={team} />}
        <div className="cc-template-note">
          <b>Template (parent workspace)</b>
          <p>Shared data model, 78 metrics, the standard dashboards and AI context. Exzeo internal only: the Data & Analytics team manages it, Customer Success views all carriers side by side.</p>
        </div>
      </div>
      <div className="cc-lanes">
        {TIERS.map((tier) => {
          const wss = children.filter((w) => tierOf(w) === tier.key);
          return (
            <div key={tier.key} className={`cc-lane ${tier.key}`}>
              <div className="cc-lane-h">
                <span className={`tier-badge ${tier.key}`}>{tier.title}</span>
                <p>{tier.what}</p>
                <dl>
                  <dt>Isolation</dt>
                  <dd>{tier.isolation}</dd>
                  <dt>Permissions</dt>
                  <dd>{tier.can}</dd>
                </dl>
              </div>
              {wss.map((w) => (
                <WsCard key={w.id} w={w} users={usersIn(w.id)} />
              ))}
            </div>
          );
        })}
      </div>
      {unused.length > 0 && (
        <div className="cc-lanes" style={{ marginTop: 14 }}>
          <div className="cc-lane analytics">
            <div className="cc-lane-h">
              <span className="tier-badge analytics">Standard + custom</span>
              <p>Carriers without a demo user: the standard set with their own data. Open as admin to show them.</p>
            </div>
            {unused.map((w) => (
              <WsCard key={w.id} w={w} users={[]} />
            ))}
          </div>
        </div>
      )}

      <div className="section-title">
        <h2>2 · Five layers</h2>
        <span className="muted small">Every workspace uses the same layers. All are enforced by GoodData, not by this app.</span>
      </div>
      <div className="cc-layers">
        {LAYERS.map((l) => (
          <div key={l.title} className="card cc-layer">
            <div className="cc-layer-h">
              <Icon name={l.icon} size={16} /> <b>{l.title}</b>
            </div>
            <div className="cc-layer-q">{l.question}</div>
            <div className="cc-layer-how">{l.how}</div>
            <div className="muted small">{l.example}</div>
          </div>
        ))}
      </div>

      <div className="section-title">
        <h2>3 · Who sees what</h2>
        <span className="muted small">One row per user, as GoodData resolves it. “View as” switches to that user.</span>
      </div>
      <div className="card">
        <table className="matrix cc-who">
          <thead>
            <tr>
              <th>User</th>
              <th>Workspace</th>
              <th>Carrier data</th>
              <th>Standard dashboards</th>
              <th className="c">Build own</th>
              <th className="c">AI</th>
              <th className="c">Export</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {[...team, ...TIERS.flatMap((tier) => users.filter((p) => p.tierKey === tier.key))].map((p) => {
              const perms = permsOf(p);
              const internal = p.client === "Exzeo";
              return (
                <tr key={p.id}>
                  <td>
                    <div className="who">
                      <span className={`avatar ${p.tierKey}`}>{p.initials}</span>
                      <div>
                        <b>{p.name}</b>
                        <small>{p.role.split(" · ")[0]}</small>
                      </div>
                    </div>
                  </td>
                  <td>
                    <span className={`tier-badge ${p.tierKey}`}>{p.tier}</span>
                    <small className="cc-sub">{p.client === "Exzeo" && p.id !== "admin" ? "template (view) + every carrier workspace (analyze)" : <code>{p.workspace}</code>}</small>
                  </td>
                  <td>
                    <b>{p.client}</b>
                    <small className="cc-sub">{internal ? "all carriers" : "own carrier workspace only"}</small>
                  </td>
                  <td>
                    <div className="cc-products">
                      {p.products.map((x) => (
                        <span key={x} className="chip muted">{x}</span>
                      ))}
                    </div>
                  </td>
                  <td className="c"><Check on={has(perms, "ANALYZE")} label="ANALYZE" /></td>
                  <td className="c"><Check on={has(perms, "USE_AI_ASSISTANT")} label="USE_AI_ASSISTANT" /></td>
                  <td className="c"><Check on={has(perms, "EXPORT")} label="EXPORT" /></td>
                  <td>
                    <button
                      className="btn"
                      disabled={!p.available}
                      onClick={() => switchPersona(p.id, null).then(() => toast(`Now viewing as ${p.name}`))}
                    >
                      View as →
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <div className="section-title">
        <h2>4 · AI agents</h2>
        <span className="muted small">Configured once in AI Hub and assigned to user groups: every carrier user in the group (and Exzeo Customer Success and Data teams) can use them.</span>
      </div>
      <div className="card">
        <table className="matrix">
          <thead>
            <tr>
              <th>Agent</th>
              <th>Skills</th>
              <th>Assigned to</th>
              {personas.map((p) => (
                <th key={p.id} className="c" title={`${p.name} · ${p.tier}`}>
                  <span className={`avatar sm ${p.tierKey}`} style={{ margin: "0 auto" }}>{p.initials}</span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {featured.map((a) => {
              const st = agentStyle(a.id);
              return (
                <tr key={a.id}>
                  <td>
                    <div className="agent-name">
                      <span className="ico" style={{ background: st.bg, color: st.fg }}><Icon name={st.ico} size={16} /></span>
                      <div>
                        <b>{a.name}</b>
                        <div className="muted small" style={{ maxWidth: 320 }}>{a.description}</div>
                      </div>
                    </div>
                  </td>
                  <td>
                    <div className="skills">
                      {(a.skills || []).slice(0, 4).map((s) => (
                        <span key={s} className="skill">{SKILL_LABEL[s] || s}</span>
                      ))}
                    </div>
                  </td>
                  <td>
                    {a.availableToAll ? (
                      <span className="chip ok">Everyone</span>
                    ) : (
                      a.groups.map((g) => (
                        <span key={g} className="chip muted" style={{ marginRight: 4 }}>{groupName(g)}</span>
                      ))
                    )}
                  </td>
                  {personas.map((p) => (
                    <td key={p.id} className="c">
                      <Check on={agentAccess(o, a, p.id)} />
                    </td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <div style={{ height: 40 }} />
    </div>
  );
}

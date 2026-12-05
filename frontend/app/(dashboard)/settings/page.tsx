"use client";

import { useEffect, useState } from "react";
import {
  Settings,
  Users,
  Plus,
  Edit,
  Shield,
  Lock,
  Palette,
  Sliders,
  Check,
} from "lucide-react";
import { toast } from "sonner";
import { NAME_PROPS, PASSWORD_HINT, PASSWORD_PROPS, passwordProblem } from "@/lib/validation";
import Header from "@/components/layout/Header";
import Button from "@/components/ui/Button";
import Input, { Select } from "@/components/ui/Input";
import Modal from "@/components/shared/Modal";
import EmptyState from "@/components/shared/EmptyState";
import DataTable from "@/components/ui/DataTable";
import { usersApi, settingsApi } from "@/lib/api";
import type { User, UserRole, BrandingSettings, DefaultSettings } from "@/types";
import { formatDate } from "@/lib/utils";
import { useAuth } from "@/contexts/AuthContext";
import { setAccessToken } from "@/lib/auth";
import { usePaginatedList } from "@/hooks/usePaginatedList";

const ROLES: { value: UserRole; label: string }[] = [
  { value: "SUPER_ADMIN", label: "Super Admin" },
  { value: "ADDA_MANAGER", label: "Adda Manager" },
  { value: "CONTRACTOR", label: "Contractor" },
  { value: "DUMPER_OWNER", label: "Dumper Owner" },
  { value: "DRIVER", label: "Driver" },
  { value: "FUEL_PROVIDER", label: "Fuel Provider" },
  { value: "MATERIAL_PROVIDER", label: "Material Provider" },
];

const BLANK_USER_FORM = {
  email: "",
  full_name: "",
  role: "CONTRACTOR" as UserRole,
  password: "",
  is_active: true,
};

const roleColor: Record<string, string> = {
  SUPER_ADMIN: "bg-red-100 text-red-700",
  ADDA_MANAGER: "bg-blue-100 text-blue-700",
  CONTRACTOR: "bg-purple-100 text-purple-700",
  DUMPER_OWNER: "bg-green-100 text-green-700",
  DRIVER: "bg-gray-100 text-gray-700",
  FUEL_PROVIDER: "bg-orange-100 text-orange-700",
  MATERIAL_PROVIDER: "bg-amber-100 text-amber-800",
};

type SettingsTab = "profile" | "users" | "branding" | "defaults";

export default function SettingsPage() {
  const { user: currentUser } = useAuth();
  const isAdmin = currentUser?.role === "SUPER_ADMIN";
  const [tab, setTab] = useState<SettingsTab>("profile");

  const {
    items: users,
    total: usersTotal,
    page: usersPage,
    pageSize,
    setPage: setUsersPage,
    loading: loadingUsers,
    reload: reloadUsers,
  } = usePaginatedList<User>(usersApi.list, {}, "");

  const [showUserModal, setShowUserModal] = useState(false);
  const [editingUser, setEditingUser] = useState<User | null>(null);
  const [userForm, setUserForm] = useState(BLANK_USER_FORM);
  const [saving, setSaving] = useState(false);
  const [approvingId, setApprovingId] = useState<string | null>(null);

  const [branding, setBranding] = useState<BrandingSettings>({
    company_name: "Jeevay Rana Brothers Stone Suppliers",
    logo_url: "",
  });
  const [defaults, setDefaults] = useState<DefaultSettings>({
    default_commission_type: "FIXED_AMOUNT",
    default_royalty_paid_by: "ADDA_MANAGER",
  });
  const [loadingSettings, setLoadingSettings] = useState(false);

  const [profileForm, setProfileForm] = useState({
    full_name: currentUser?.full_name || "",
    current_password: "",
    new_password: "",
    confirm_password: "",
  });

  useEffect(() => {
    if (currentUser?.full_name) {
      setProfileForm((f) => ({ ...f, full_name: currentUser.full_name }));
    }
  }, [currentUser?.full_name]);

  useEffect(() => {
    if (!isAdmin) return;
    if (tab === "branding" || tab === "defaults") {
      setLoadingSettings(true);
      const loaders =
        tab === "branding"
          ? [settingsApi.getBranding().then(setBranding)]
          : [settingsApi.getDefaults().then(setDefaults)];
      Promise.all(loaders)
        .catch(() => toast.error("Failed to load settings"))
        .finally(() => setLoadingSettings(false));
    }
  }, [tab, isAdmin]);

  async function handleApprove(u: User) {
    setApprovingId(u.id);
    try {
      await usersApi.update(u.id, { is_active: true });
      toast.success(`${u.full_name || u.email} approved`);
      reloadUsers();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Failed to approve user");
    } finally {
      setApprovingId(null);
    }
  }

  function openCreateUser() {
    setEditingUser(null);
    setUserForm(BLANK_USER_FORM);
    setShowUserModal(true);
  }

  function openEditUser(u: User) {
    setEditingUser(u);
    setUserForm({
      email: u.email,
      full_name: u.full_name || "",
      role: u.role,
      password: "",
      is_active: u.is_active,
    });
    setShowUserModal(true);
  }

  async function handleUserSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      const payload: Record<string, unknown> = {
        email: userForm.email,
        full_name: userForm.full_name,
        role: userForm.role,
        is_active: userForm.is_active,
      };
      if (userForm.password) {
        const problem = passwordProblem(userForm.password, userForm.email, userForm.full_name);
        if (problem) {
          toast.error(problem);
          setSaving(false);
          return;
        }
        payload.password = userForm.password;
      }
      if (editingUser) {
        await usersApi.update(editingUser.id, payload);
        toast.success("User updated");
      } else {
        if (!userForm.password) {
          toast.error("Password is required for new users");
          setSaving(false);
          return;
        }
        await usersApi.create({
          email: userForm.email,
          full_name: userForm.full_name,
          role: userForm.role,
          password: userForm.password,
        });
        toast.success("User created");
      }
      setShowUserModal(false);
      reloadUsers();
    } catch {
      toast.error("Save failed");
    } finally {
      setSaving(false);
    }
  }

  async function handleProfileSave(e: React.FormEvent) {
    e.preventDefault();
    if (profileForm.new_password && profileForm.new_password !== profileForm.confirm_password) {
      toast.error("New passwords do not match");
      return;
    }
    if (profileForm.new_password) {
      if (!profileForm.current_password) {
        toast.error("Enter your current password");
        return;
      }
      const problem = passwordProblem(profileForm.new_password, currentUser?.email, profileForm.full_name);
      if (problem) {
        toast.error(problem);
        return;
      }
    }
    setSaving(true);
    try {
      await usersApi.updateMe({ full_name: profileForm.full_name });
      if (profileForm.new_password) {
        const res = await usersApi.changePassword(profileForm.current_password, profileForm.new_password);
        setAccessToken(res.access_token); // other devices are now signed out; keep this one
        toast.success("Password changed — you've been signed out on all other devices");
      } else {
        toast.success("Profile updated");
      }
      setProfileForm((f) => ({
        ...f,
        current_password: "",
        new_password: "",
        confirm_password: "",
      }));
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Update failed");
    } finally {
      setSaving(false);
    }
  }

  async function handleBrandingSave(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      const updated = await settingsApi.updateBranding({
        company_name: branding.company_name,
        logo_url: branding.logo_url || null,
      });
      setBranding(updated);
      toast.success("Branding updated");
    } catch {
      toast.error("Failed to save branding");
    } finally {
      setSaving(false);
    }
  }

  async function handleDefaultsSave(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      const updated = await settingsApi.updateDefaults(defaults);
      setDefaults(updated);
      toast.success("Defaults updated");
    } catch {
      toast.error("Failed to save defaults");
    } finally {
      setSaving(false);
    }
  }

  const tabs: { id: SettingsTab; label: string; icon: React.ReactNode; adminOnly?: boolean }[] = [
    { id: "profile", label: "My Profile", icon: <Settings className="w-4 h-4" /> },
    { id: "users", label: "User Management", icon: <Users className="w-4 h-4" />, adminOnly: true },
    { id: "branding", label: "Branding", icon: <Palette className="w-4 h-4" />, adminOnly: true },
    { id: "defaults", label: "Defaults", icon: <Sliders className="w-4 h-4" />, adminOnly: true },
  ];

  return (
    <div className="flex-1">
      <Header title="Settings" subtitle="Manage profile, users, and system configuration" />

      <div className="p-6 space-y-6">
        <div className="flex flex-wrap border-b border-gray-200 gap-1">
          {tabs
            .filter((t) => !t.adminOnly || isAdmin)
            .map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setTab(t.id)}
                className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
                  tab === t.id
                    ? "border-brand-600 text-brand-700"
                    : "border-transparent text-gray-500 hover:text-gray-700"
                }`}
              >
                <div className="flex items-center gap-2">
                  {t.icon}
                  {t.label}
                </div>
              </button>
            ))}
        </div>

        {tab === "profile" && (
          <div className="max-w-xl mx-auto">
            <div className="bg-white rounded-xl border border-gray-200 p-4">
              <div className="flex items-center gap-4 mb-6">
                <div className="w-16 h-16 rounded-full bg-brand-100 flex items-center justify-center text-2xl font-bold text-brand-700">
                  {currentUser?.full_name?.charAt(0) || currentUser?.email?.charAt(0) || "?"}
                </div>
                <div>
                  <div className="font-semibold text-gray-900">{currentUser?.full_name || "User"}</div>
                  <div className="text-sm text-gray-500">{currentUser?.email}</div>
                  <span
                    className={`inline-flex mt-1 px-2 py-0.5 rounded-full text-xs font-medium ${roleColor[currentUser?.role || ""] || "bg-gray-100 text-gray-600"}`}
                  >
                    {currentUser?.role?.replace("_", " ")}
                  </span>
                </div>
              </div>

              <form onSubmit={handleProfileSave} className="space-y-4">
                <Input
                  label="Full Name"
                  value={profileForm.full_name}
                  onChange={(e) => setProfileForm((f) => ({ ...f, full_name: e.target.value }))}
                />
                <hr />
                <div className="flex items-center gap-2 text-sm font-medium text-gray-700">
                  <Lock className="w-4 h-4" />
                  Change Password (optional)
                </div>
                <Input
                  label="Current Password"
                  type="password"
                  value={profileForm.current_password}
                  onChange={(e) =>
                    setProfileForm((f) => ({ ...f, current_password: e.target.value }))
                  }
                  placeholder="Enter current password"
                />
                <div className="grid grid-cols-2 gap-4">
                  <Input
                    label="New Password"
                    {...PASSWORD_PROPS}
                    hint={PASSWORD_HINT}
                    value={profileForm.new_password}
                    onChange={(e) =>
                      setProfileForm((f) => ({ ...f, new_password: e.target.value }))
                    }
                    placeholder="Min 8 characters"
                  />
                  <Input
                    label="Confirm New Password"
                    type="password"
                    value={profileForm.confirm_password}
                    onChange={(e) =>
                      setProfileForm((f) => ({ ...f, confirm_password: e.target.value }))
                    }
                    placeholder="Re-enter password"
                  />
                </div>
                <div className="pt-2">
                  <Button type="submit" loading={saving}>
                    Save Changes
                  </Button>
                </div>
              </form>
            </div>
          </div>
        )}

        {tab === "users" && isAdmin && (
          <div className="space-y-4">
            <div className="flex justify-end">
              <Button onClick={openCreateUser} icon={<Plus className="w-4 h-4" />}>
                Add User
              </Button>
            </div>
            {!loadingUsers && users.length === 0 ? (
              <EmptyState
                title="No users"
                description="Create user accounts to grant system access"
                icon={<Users className="w-8 h-8" />}
                action={
                  <Button onClick={openCreateUser} icon={<Plus className="w-4 h-4" />}>
                    Add User
                  </Button>
                }
              />
            ) : (
              <DataTable
                columns={[
                  {
                    key: "user",
                    header: "User",
                    render: (u) => (
                      <div className="flex items-center gap-2">
                        <div className="w-8 h-8 rounded-full bg-brand-100 flex items-center justify-center text-sm font-bold text-brand-700">
                          {u.full_name?.charAt(0) || u.email.charAt(0)}
                        </div>
                        <div>
                          <div className="font-medium text-gray-900">{u.full_name || "—"}</div>
                          <div className="text-xs text-gray-500">{u.email}</div>
                        </div>
                      </div>
                    ),
                  },
                  {
                    key: "role",
                    header: "Role",
                    render: (u) => (
                      <span
                        className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium ${roleColor[u.role] || "bg-gray-100 text-gray-600"}`}
                      >
                        <Shield className="w-3 h-3" />
                        {u.role.replace("_", " ")}
                      </span>
                    ),
                  },
                  {
                    key: "status",
                    header: "Status",
                    render: (u) => (
                      <span
                        className={`inline-flex px-2 py-0.5 rounded-full text-xs font-medium ${u.is_active ? "bg-green-100 text-green-800" : "bg-red-100 text-red-700"}`}
                      >
                        {u.is_active ? "Active" : "Inactive"}
                      </span>
                    ),
                  },
                  {
                    key: "created_at",
                    header: "Joined",
                    hideOnMobile: true,
                    render: (u) => (
                      <span className="text-gray-500 text-xs">{formatDate(u.created_at)}</span>
                    ),
                  },
                  {
                    key: "actions",
                    header: "Actions",
                    render: (u) =>
                      u.id !== currentUser?.id ? (
                        <div className="flex items-center gap-2">
                          {!u.is_active && (
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                handleApprove(u);
                              }}
                              disabled={approvingId === u.id}
                              className="flex items-center gap-1 px-2 py-1 text-xs font-medium text-green-700 bg-green-50 hover:bg-green-100 rounded-lg disabled:opacity-50"
                            >
                              <Check className="w-3.5 h-3.5" />
                              {approvingId === u.id ? "Approving…" : "Approve"}
                            </button>
                          )}
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              openEditUser(u);
                            }}
                            className="p-1 text-gray-400 hover:text-brand-600 rounded"
                          >
                            <Edit className="w-4 h-4" />
                          </button>
                        </div>
                      ) : null,
                  },
                ]}
                data={users}
                total={usersTotal}
                page={usersPage}
                pageSize={pageSize}
                onPageChange={setUsersPage}
                loading={loadingUsers}
                rowKey={(u) => u.id}
                emptyMessage="No users found"
              />
            )}
          </div>
        )}

        {tab === "branding" && isAdmin && (
          <div className="max-w-xl mx-auto">
            <div className="bg-white rounded-xl border border-gray-200 p-4">
              {loadingSettings ? (
                <div className="py-12 text-center text-gray-400">Loading…</div>
              ) : (
                <form onSubmit={handleBrandingSave} className="space-y-4">
                  <Input
                    label="Company Name"
                    value={branding.company_name}
                    onChange={(e) =>
                      setBranding((b) => ({ ...b, company_name: e.target.value }))
                    }
                    required
                  />
                  <Input
                    label="Logo URL"
                    value={branding.logo_url ?? ""}
                    onChange={(e) =>
                      setBranding((b) => ({ ...b, logo_url: e.target.value }))
                    }
                    placeholder="https://…"
                    hint="Optional URL to company logo for reports and headers"
                  />
                  <div>
                    <p className="text-sm font-medium text-gray-700 mb-1.5">App logo</p>
                    <div className="p-4 rounded-lg bg-primary border border-accent/40">
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img
                        src="/logo.png"
                        alt="Jeevay Rana Brothers logo"
                        className="h-16 object-contain mx-auto"
                      />
                    </div>
                    <p className="text-xs text-gray-500 mt-1">
                      Default crest on navy. Custom URL below is used on reports if set.
                    </p>
                  </div>
                  {branding.logo_url && (
                    <div className="p-4 rounded-lg bg-primary border border-accent/50">
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img
                        src={branding.logo_url}
                        alt="Custom logo preview"
                        className="max-h-16 object-contain mx-auto"
                      />
                    </div>
                  )}
                  <Button type="submit" loading={saving}>
                    Save Branding
                  </Button>
                </form>
              )}
            </div>
          </div>
        )}

        {tab === "defaults" && isAdmin && (
          <div className="max-w-xl mx-auto">
            <div className="bg-white rounded-xl border border-gray-200 p-4">
              {loadingSettings ? (
                <div className="py-12 text-center text-gray-400">Loading…</div>
              ) : (
                <form onSubmit={handleDefaultsSave} className="space-y-4">
                  <Select
                    label="Default Commission Type"
                    value={defaults.default_commission_type}
                    onChange={(e) =>
                      setDefaults((d) => ({
                        ...d,
                        default_commission_type: e.target.value,
                      }))
                    }
                    options={[
                      { value: "FIXED_AMOUNT", label: "Fixed Amount" },
                      { value: "PERCENTAGE", label: "Percentage" },
                      { value: "PER_TON", label: "Per Ton" },
                    ]}
                  />
                  <Select
                    label="Default Royalty Paid By"
                    value={defaults.default_royalty_paid_by}
                    onChange={(e) =>
                      setDefaults((d) => ({
                        ...d,
                        default_royalty_paid_by: e.target.value,
                      }))
                    }
                    options={[
                      { value: "ADDA_MANAGER", label: "Adda Manager" },
                      { value: "CONTRACTOR", label: "Contractor" },
                    ]}
                  />
                  <Button type="submit" loading={saving}>
                    Save Defaults
                  </Button>
                </form>
              )}
            </div>
          </div>
        )}
      </div>

      <Modal
        open={showUserModal}
        onClose={() => setShowUserModal(false)}
        title={editingUser ? "Edit User" : "Add User"}
      >
        <form onSubmit={handleUserSubmit} className="space-y-4">
          <Input
            label="Email *"
            type="email"
            value={userForm.email}
            onChange={(e) => setUserForm((f) => ({ ...f, email: e.target.value }))}
            required
            disabled={!!editingUser}
          />
          <Input
            label="Full Name"
            {...NAME_PROPS}
            value={userForm.full_name}
            onChange={(e) => setUserForm((f) => ({ ...f, full_name: e.target.value }))}
          />
          <Select
            label="Role *"
            value={userForm.role}
            onChange={(e) =>
              setUserForm((f) => ({ ...f, role: e.target.value as UserRole }))
            }
            options={ROLES.map((r) => ({ value: r.value, label: r.label }))}
          />
          <Input
            label={editingUser ? "New Password (leave blank to keep current)" : "Password *"}
            {...PASSWORD_PROPS}
            hint={PASSWORD_HINT}
            value={userForm.password}
            onChange={(e) => setUserForm((f) => ({ ...f, password: e.target.value }))}
            required={!editingUser}
            placeholder="Min 8 characters"
          />
          <div className="flex items-center gap-2">
            <input
              type="checkbox"
              id="user-active"
              checked={userForm.is_active}
              onChange={(e) => setUserForm((f) => ({ ...f, is_active: e.target.checked }))}
              className="rounded"
            />
            <label htmlFor="user-active" className="text-sm text-gray-700">
              Account Active
            </label>
          </div>
          <div className="flex justify-end gap-3 pt-2">
            <Button variant="outline" type="button" onClick={() => setShowUserModal(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={saving}>
              {editingUser ? "Update" : "Create User"}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

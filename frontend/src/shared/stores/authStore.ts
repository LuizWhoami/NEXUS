import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { Membership, Organization, User } from "@/shared/types/identity";

interface AuthState {
  accessToken: string | null;
  refreshToken: string | null;
  user: User | null;
  memberships: Membership[];
  activeOrgId: string | null;
  setTokens: (access: string, refresh: string) => void;
  setSessionContext: (user: User, memberships: Membership[]) => void;
  setActiveOrgId: (orgId: string | null) => void;
  getActiveMembership: () => Membership | undefined;
  getActiveOrganization: () => Organization | null;
  clearSession: () => void;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      accessToken: null,
      refreshToken: null,
      user: null,
      memberships: [],
      activeOrgId: null,

      setTokens: (accessToken, refreshToken) => set({ accessToken, refreshToken }),

      setSessionContext: (user, memberships) => {
        const currentOrgId = get().activeOrgId;
        const stillValid = memberships.some((m) => m.organization.id === currentOrgId);
        let nextOrgId: string | null = stillValid ? currentOrgId : null;

        if (!nextOrgId && memberships.length > 0) {
          const defaultMembership = memberships.find((m) => m.is_default) ?? memberships[0];
          nextOrgId = defaultMembership.organization.id;
        }

        set({ user, memberships, activeOrgId: nextOrgId });
      },

      setActiveOrgId: (activeOrgId) => set({ activeOrgId }),

      getActiveMembership: () => {
        const { memberships, activeOrgId } = get();
        return memberships.find((m) => m.organization.id === activeOrgId);
      },

      getActiveOrganization: () => {
        const membership = get().getActiveMembership();
        return membership ? membership.organization : null;
      },

      clearSession: () =>
        set({
          accessToken: null,
          refreshToken: null,
          user: null,
          memberships: [],
          activeOrgId: null,
        }),
    }),
    {
      name: "nexus-auth-storage",
      partialize: (state) => ({
        accessToken: state.accessToken,
        refreshToken: state.refreshToken,
        activeOrgId: state.activeOrgId,
      }),
    }
  )
);

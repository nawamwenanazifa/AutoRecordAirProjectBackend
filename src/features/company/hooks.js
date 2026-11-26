import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import * as api from "./api";

export const companyKeys = { all: ["companies"] };

export function useCompanies() {
  return useQuery({
    queryKey: companyKeys.all,
    queryFn: api.listCompanies,
  });
}

export function useCreateCompany() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload) => api.createCompany(payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: companyKeys.all }),
  });
}
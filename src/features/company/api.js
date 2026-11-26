import { httpGet, httpPost } from "../../services/api";

export async function listCompanies() {
  return httpGet("/companies/");
}

export async function createCompany(payload) {
  return httpPost("/companies/", payload);
}
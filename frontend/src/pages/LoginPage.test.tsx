import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { useAuthStore } from "../stores/authStore";
import { LoginPage } from "./LoginPage";

vi.mock("../components/AvatarCanvas", () => ({
  AVATAR_RENDER_REVISION: "test-avatar-revision",
  AvatarCanvas: () => <div data-testid="avatar" />,
}));

describe("LoginPage", () => {
  beforeEach(() => {
    useAuthStore.setState({
      accessToken: null,
      user: null,
      bootstrapping: false,
      startupError: "",
    });
  });

  it("does not send registration when the passwords differ", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<LoginPage />);

    await user.click(screen.getByRole("button", { name: "新建档案" }));
    await user.type(screen.getByLabelText("用户名"), "ocean_user");
    await user.type(screen.getByLabelText("密码"), "password-one");
    await user.type(screen.getByLabelText("确认密码"), "password-two");
    await user.click(screen.getByRole("button", { name: "创建并进入" }));

    expect(screen.getByRole("alert").textContent).toContain(
      "两次输入的密码不一致",
    );
    expect(fetchMock).not.toHaveBeenCalled();
  });
});

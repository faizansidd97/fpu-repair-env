// Smoke test for double_to_float and int_to_float: a few ordinary conversions, sink always ready.
// Run: iverilog -g2005 -o /tmp/smoke tb/tb_smoke.v rtl/*.v && vvp -n /tmp/smoke
`timescale 1ns/1ps
module tb_smoke;
  reg clk = 0;
  reg rst = 1;
  reg [63:0] d_in = 0;
  reg [31:0] i_in = 0;
  reg d_stb = 0, i_stb = 0;
  wire [31:0] d_out, i_out;
  wire d_out_stb, i_out_stb, d_ack, i_ack;

  double_to_float d2f(
    .input_a(d_in), .input_a_stb(d_stb), .output_z_ack(1'b1), .clk(clk), .rst(rst),
    .output_z(d_out), .output_z_stb(d_out_stb), .input_a_ack(d_ack));

  int_to_float i2f(
    .input_a(i_in), .input_a_stb(i_stb), .output_z_ack(1'b1), .clk(clk), .rst(rst),
    .output_z(i_out), .output_z_stb(i_out_stb), .input_a_ack(i_ack));

  always #5 clk = ~clk;

  integer fails = 0;

  task check_d;
    input [63:0] a;
    input [31:0] want;
    begin
      @(negedge clk); d_in = a; d_stb = 1;
      while (!d_ack) @(negedge clk);
      @(negedge clk); d_stb = 0;
      while (!d_out_stb) @(negedge clk);
      if (d_out !== want) begin
        fails = fails + 1;
        $display("FAIL double_to_float(%h) = %h, expected %h", a, d_out, want);
      end
      @(negedge clk);
    end
  endtask

  task check_i;
    input [31:0] a;
    input [31:0] want;
    begin
      @(negedge clk); i_in = a; i_stb = 1;
      while (!i_ack) @(negedge clk);
      @(negedge clk); i_stb = 0;
      while (!i_out_stb) @(negedge clk);
      if (i_out !== want) begin
        fails = fails + 1;
        $display("FAIL int_to_float(%h) = %h, expected %h", a, i_out, want);
      end
      @(negedge clk);
    end
  endtask

  initial begin
    repeat (3) @(negedge clk);
    rst = 0;
    check_d(64'h3ff8000000000000, 32'h3fc00000); // 1.5
    check_d(64'hc00a000000000000, 32'hc0500000); // -3.25
    check_d(64'h3fb999999999999a, 32'h3dcccccd); // 0.1
    check_d(64'h405edd2f1a9fbe77, 32'h42f6e979); // 123.456
    check_d(64'h46293e5939a08cea, 32'h7149f2ca); // 1e30
    check_d(64'h37d0000000000000, 32'h00080000); // 2^-130, a subnormal result
    check_d(64'h8000000000000000, 32'h80000000); // -0
    check_i(32'h00000000, 32'h00000000);         // 0
    check_i(32'h00000001, 32'h3f800000);         // 1
    check_i(32'hffffffff, 32'hbf800000);         // -1
    check_i(32'h000003e8, 32'h447a0000);         // 1000
    check_i(32'hfffe1dc0, 32'hc7f12000);         // -123456
    check_i(32'h05f5e107, 32'h4cbebc21);         // 100000007
    check_i(32'h7fffffff, 32'h4f000000);         // 2^31 - 1
    if (fails == 0) $display("SMOKE PASS");
    else $display("SMOKE FAIL (%0d)", fails);
    $finish;
  end
endmodule

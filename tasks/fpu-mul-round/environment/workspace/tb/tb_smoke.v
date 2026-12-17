// Smoke test for double_multiplier: a few ordinary products, sink always ready.
// Run: iverilog -g2005 -o /tmp/smoke tb/tb_smoke.v rtl/*.v && vvp -n /tmp/smoke
`timescale 1ns/1ps
module tb_smoke;
  reg clk = 0;
  reg rst = 1;
  reg [63:0] input_a = 0, input_b = 0;
  reg input_a_stb = 0, input_b_stb = 0;
  wire [63:0] output_z;
  wire output_z_stb, input_a_ack, input_b_ack;

  double_multiplier dut(
    .input_a(input_a), .input_b(input_b),
    .input_a_stb(input_a_stb), .input_b_stb(input_b_stb),
    .output_z_ack(1'b1), .clk(clk), .rst(rst),
    .output_z(output_z), .output_z_stb(output_z_stb),
    .input_a_ack(input_a_ack), .input_b_ack(input_b_ack));

  always #5 clk = ~clk;

  integer fails = 0;

  task check;
    input [63:0] a, b, want;
    begin
      @(negedge clk); input_a = a; input_a_stb = 1;
      while (!input_a_ack) @(negedge clk);
      @(negedge clk); input_a_stb = 0; input_b = b; input_b_stb = 1;
      while (!input_b_ack) @(negedge clk);
      @(negedge clk); input_b_stb = 0;
      while (!output_z_stb) @(negedge clk);
      if (output_z !== want) begin
        fails = fails + 1;
        $display("FAIL %h * %h = %h, expected %h", a, b, output_z, want);
      end
      @(negedge clk);
    end
  endtask

  initial begin
    repeat (3) @(negedge clk);
    rst = 0;
    check(64'h3ff8000000000000, 64'h4000000000000000, 64'h4008000000000000); // 1.5 * 2
    check(64'h400a000000000000, 64'hbfe0000000000000, 64'hbffa000000000000); // 3.25 * -0.5
    check(64'hc01c000000000000, 64'hc020000000000000, 64'h404c000000000000); // -7 * -8
    check(64'h3fb999999999999a, 64'h4024000000000000, 64'h3ff0000000000000); // 0.1 * 10
    check(64'h405edd2f1a9fbe77, 64'h3f50624dd2f1a9fc, 64'h3fbf9acffa7eb6c0); // 123.456 * 0.001
    check(64'h0170000000000000, 64'h3e10000000000000, 64'h0000100000000000); // 2^-1000 * 2^-30
    check(64'h0000000000000000, 64'hc014000000000000, 64'h8000000000000000); // 0 * -5
    if (fails == 0) $display("SMOKE PASS");
    else $display("SMOKE FAIL (%0d)", fails);
    $finish;
  end
endmodule
